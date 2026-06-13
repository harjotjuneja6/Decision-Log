import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from database import get_db, init_db
from seed import seed
from llm.factory import get_llm
from models import Channel, Decision
from schemas import (
    AnalyzeResponse,
    ChannelCreate,
    ChannelResponse,
    DecisionResponse,
    DecisionUpdate,
    MessageIn,
    SearchResponse,
)
from services.detector import detect_decision
from services.drafter import generate_draft
from services.search import search_decisions
from services.surfacing import find_related_decision

load_dotenv()

DETECTION_THRESHOLD = float(os.getenv("DETECTION_THRESHOLD", "0.75"))

app = FastAPI(title="DecisionLog API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    init_db()
    seed()


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Channels
# ---------------------------------------------------------------------------

@app.post("/channels", response_model=ChannelResponse)
def create_or_get_channel(payload: ChannelCreate, db: Session = Depends(get_db)):
    channel = db.query(Channel).filter(Channel.name == payload.name).first()
    if not channel:
        channel = Channel(id=str(uuid4()), name=payload.name)
        db.add(channel)
        db.commit()
        db.refresh(channel)
    return channel


@app.get("/channels", response_model=List[ChannelResponse])
def list_channels(db: Session = Depends(get_db)):
    return db.query(Channel).order_by(Channel.created_at).all()


# ---------------------------------------------------------------------------
# Analyze — core endpoint (calls all 4 service functions)
# ---------------------------------------------------------------------------

@app.post("/channels/{channel_id}/analyze", response_model=AnalyzeResponse)
async def analyze(
    channel_id: str,
    messages: List[MessageIn],
    db: Session = Depends(get_db),
):
    """
    Accepts the full conversation so far and runs the detection pipeline:
      1. detect_decision()       — is a decision being made?
      2. generate_draft()        — extract structured decision record
      3. find_related_decision() — has this topic already been decided?
    """
    channel = db.query(Channel).filter(Channel.id == channel_id).first()
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")

    llm = get_llm()
    msg_dicts = [{"author": m.author, "content": m.content} for m in messages]

    # Step 1 — Detect
    try:
        detection = await detect_decision(msg_dicts, llm)
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))

    draft_resp = None
    related_resp = None

    # Step 2 — Draft (only when detection fires above threshold)
    if detection.detected and detection.confidence >= DETECTION_THRESHOLD:
        try:
            draft = await generate_draft(msg_dicts, detection.confidence, llm)
            decision = Decision(
                id=str(uuid4()),
                channel_id=channel_id,
                decision_text=draft.decision_text,
                context=draft.context,
                alternatives=draft.alternatives,
                rationale=draft.rationale,
                owner=draft.owner,
                tags=draft.tags,
                status="draft",
                confidence=draft.confidence,
                source_messages=msg_dicts,
            )
            db.add(decision)
            db.commit()
            db.refresh(decision)
            draft_resp = DecisionResponse.model_validate(decision)
        except NotImplementedError as e:
            raise HTTPException(status_code=501, detail=str(e))

    # Step 3 — Proactive surfacing (silently skipped if not yet implemented)
    confirmed = (
        db.query(Decision)
        .filter(Decision.channel_id == channel_id, Decision.status == "confirmed")
        .order_by(Decision.created_at.desc())
        .all()
    )
    if confirmed:
        confirmed_dicts = [_to_dict(d) for d in confirmed]
        try:
            related = await find_related_decision(msg_dicts[-10:], confirmed_dicts, llm)
            if related:
                rec = db.query(Decision).filter(Decision.id == related["id"]).first()
                if rec:
                    related_resp = DecisionResponse.model_validate(rec)
        except NotImplementedError:
            pass  # Surfacing is the last task — don't block the rest of the flow

    return AnalyzeResponse(
        detection={
            "detected": detection.detected,
            "confidence": detection.confidence,
            "reasoning": detection.reasoning,
        },
        draft=draft_resp,
        related=related_resp,
    )


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------

@app.get("/channels/{channel_id}/decisions", response_model=List[DecisionResponse])
def list_decisions(channel_id: str, db: Session = Depends(get_db)):
    return (
        db.query(Decision)
        .filter(Decision.channel_id == channel_id, Decision.status == "confirmed")
        .order_by(Decision.created_at.desc())
        .all()
    )


@app.post("/decisions/{decision_id}/confirm", response_model=DecisionResponse)
def confirm_decision(
    decision_id: str,
    update: Optional[DecisionUpdate] = None,
    db: Session = Depends(get_db),
):
    decision = db.query(Decision).filter(Decision.id == decision_id).first()
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found")
    if decision.status != "draft":
        raise HTTPException(status_code=400, detail="Only draft decisions can be confirmed")

    if update:
        if update.decision_text is not None:
            decision.decision_text = update.decision_text
        if update.context is not None:
            decision.context = update.context
        if update.alternatives is not None:
            decision.alternatives = update.alternatives
        if update.rationale is not None:
            decision.rationale = update.rationale
        if update.owner is not None:
            decision.owner = update.owner

    decision.status = "confirmed"
    decision.confirmed_at = datetime.utcnow()
    db.commit()
    db.refresh(decision)
    return decision


@app.post("/decisions/{decision_id}/dismiss")
def dismiss_decision(decision_id: str, db: Session = Depends(get_db)):
    decision = db.query(Decision).filter(Decision.id == decision_id).first()
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found")
    decision.status = "dismissed"
    db.commit()
    return {"status": "dismissed"}


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

@app.get("/channels/{channel_id}/search", response_model=SearchResponse)
async def search(channel_id: str, q: str, db: Session = Depends(get_db)):
    confirmed = (
        db.query(Decision)
        .filter(Decision.channel_id == channel_id, Decision.status == "confirmed")
        .all()
    )
    if not confirmed:
        return SearchResponse(results=[], query=q)

    llm = get_llm()
    confirmed_dicts = [_to_dict(d) for d in confirmed]

    try:
        ranked = await search_decisions(q, confirmed_dicts, llm)
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))

    id_map = {d.id: d for d in confirmed}
    ordered = [id_map[r["id"]] for r in ranked if r["id"] in id_map]

    return SearchResponse(
        results=[DecisionResponse.model_validate(d) for d in ordered],
        query=q,
    )


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _to_dict(d: Decision) -> dict:
    return {
        "id": d.id,
        "channel_id": d.channel_id,
        "decision_text": d.decision_text,
        "context": d.context or "",
        "alternatives": d.alternatives or [],
        "rationale": d.rationale or "",
        "owner": d.owner or "",
        "status": d.status,
        "confidence": d.confidence or 0.0,
        "tags": d.tags or [],
        "source_messages": d.source_messages or [],
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "confirmed_at": d.confirmed_at.isoformat() if d.confirmed_at else None,
    }

# ---------------------------------------------------------------------------
# Frontend (production: single Render URL serves UI + API)
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND), html=True), name="frontend")
