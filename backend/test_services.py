"""
Quick smoke test for AI services against data/conversations.json.
Run from backend/: python3 test_services.py
"""
import asyncio
import json
import sys
from pathlib import Path

from database import SessionLocal, init_db
from llm.factory import get_llm
from main import _to_dict
from models import Channel, Decision
from services.detector import detect_decision
from services.drafter import generate_draft
from services.search import search_decisions
from services.surfacing import find_related_decision

DETECTION_THRESHOLD = 0.75
CONV_PATH = Path(__file__).parent.parent / "data" / "conversations.json"


async def run_detection_tests(llm, conversations):
    print("\n=== Detection tests ===")
    passed = 0
    for conv in conversations:
        expected = conv["expected"]["detected"]
        result = await detect_decision(conv["messages"], llm)
        would_draft = result.detected and result.confidence >= DETECTION_THRESHOLD
        ok = result.detected == expected
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        print(
            f"  [{status}] {conv['id']}: expected detected={expected}, "
            f"got detected={result.detected} conf={result.confidence:.2f} "
            f"draft={would_draft} — {result.reasoning[:60]}"
        )
    print(f"  {passed}/{len(conversations)} passed")
    return passed, len(conversations)


async def run_surfacing_tests(llm, conversations, confirmed_dicts):
    print("\n=== Surfacing tests ===")
    passed = 0
    for conv in conversations:
        expected = conv["expected"]["triggers_surfacing"]
        related = await find_related_decision(conv["messages"][-10:], confirmed_dicts, llm)
        got = related is not None
        ok = got == expected
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        text = related["decision_text"][:50] if related else "none"
        print(f"  [{status}] {conv['id']}: expected surfacing={expected}, got={got} — {text}")
    print(f"  {passed}/{len(conversations)} passed")
    return passed, len(conversations)


async def run_search_tests(llm, confirmed_dicts):
    print("\n=== Search tests ===")
    queries = [
        ("why did we choose PostgreSQL?", "PostgreSQL"),
        ("what did we decide about authentication?", "JWT"),
        ("what's our deployment strategy?", "ECS"),
    ]
    passed = 0
    for query, keyword in queries:
        results = await search_decisions(query, confirmed_dicts, llm)
        top = results[0]["decision_text"] if results else ""
        ok = keyword.lower() in top.lower()
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        print(f"  [{status}] '{query}' -> {top[:70] or 'no results'}")
    print(f"  {passed}/{len(queries)} passed")
    return passed, len(queries)


async def main():
    init_db()
    db = SessionLocal()
    llm = get_llm()

    with open(CONV_PATH) as f:
        conversations = json.load(f)

    channel = db.query(Channel).filter(Channel.name == "engineering-general").first()
    if not channel:
        print("ERROR: Run seed.py first")
        sys.exit(1)

    confirmed = (
        db.query(Decision)
        .filter(Decision.channel_id == channel.id, Decision.status == "confirmed")
        .all()
    )
    confirmed_dicts = [_to_dict(d) for d in confirmed]

    d_pass, d_total = await run_detection_tests(llm, conversations)
    s_pass, s_total = await run_surfacing_tests(llm, conversations, confirmed_dicts)
    q_pass, q_total = await run_search_tests(llm, confirmed_dicts)

    # Draft smoke test on conv_01
    print("\n=== Draft smoke test (conv_01) ===")
    conv01 = next(c for c in conversations if c["id"] == "conv_01")
    det = await detect_decision(conv01["messages"], llm)
    if det.detected and det.confidence >= DETECTION_THRESHOLD:
        draft = await generate_draft(conv01["messages"], det.confidence, llm)
        print(f"  decision_text: {draft.decision_text[:80]}")
        print(f"  owner: {draft.owner}, tags: {draft.tags}")
        print("  PASS" if draft.decision_text else "  FAIL")
    else:
        print(f"  SKIP — detection did not fire (detected={det.detected}, conf={det.confidence})")

    db.close()
    total_pass = d_pass + s_pass + q_pass
    total = d_total + s_total + q_total
    print(f"\n=== Overall: {total_pass}/{total} automated checks passed ===")


if __name__ == "__main__":
    asyncio.run(main())
