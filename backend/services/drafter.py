from dataclasses import dataclass
from typing import List

from llm.base import LLMProvider
from services.llm_utils import format_conversation, parse_llm_json


@dataclass
class DecisionDraft:
    decision_text: str
    context: str
    alternatives: List[str]
    rationale: str
    owner: str
    tags: List[str]
    confidence: float


DRAFT_SYSTEM_PROMPT = """You extract structured decision records from team conversations.

Respond with JSON only, no other text:
{
  "decision_text": "One clear sentence starting with 'We decided to...' or 'We will...'",
  "context": "Background / problem that prompted this decision",
  "alternatives": ["Option A", "Option B"],
  "rationale": "Why the chosen option was selected",
  "owner": "person accountable (lowercase name from chat)",
  "tags": ["technical", "database"]
}

Rules:
- decision_text must be a single sentence summarising the decision
- alternatives: only options explicitly considered and rejected, not every tool mentioned
- tags: 1-3 short lowercase topic strings
- owner: the person assigned to act on the decision, or who drove the conclusion"""


async def generate_draft(
    messages: List[dict],
    confidence: float,
    llm: LLMProvider,
) -> DecisionDraft:
    conversation = format_conversation(messages)
    user_prompt = f"Extract the decision from this conversation:\n\n{conversation}"

    try:
        response = await llm.chat(
            [
                {"role": "system", "content": DRAFT_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
        )
    except Exception:
        return DecisionDraft(
            decision_text="We made a decision (details could not be extracted)",
            context="",
            alternatives=[],
            rationale="",
            owner="Unknown",
            tags=[],
            confidence=confidence,
        )

    parsed = parse_llm_json(response)
    if not parsed:
        return DecisionDraft(
            decision_text="We made a decision (details could not be extracted)",
            context="",
            alternatives=[],
            rationale="",
            owner="Unknown",
            tags=[],
            confidence=confidence,
        )

    alternatives = parsed.get("alternatives", [])
    if not isinstance(alternatives, list):
        alternatives = []
    alternatives = [str(a).strip() for a in alternatives if str(a).strip()]

    tags = parsed.get("tags", [])
    if not isinstance(tags, list):
        tags = []
    tags = [str(t).strip().lower() for t in tags if str(t).strip()][:3]

    owner = str(parsed.get("owner", "")).strip() or "Unknown"

    return DecisionDraft(
        decision_text=str(parsed.get("decision_text", "")).strip()
        or "We made a decision (details could not be extracted)",
        context=str(parsed.get("context", "")).strip(),
        alternatives=alternatives,
        rationale=str(parsed.get("rationale", "")).strip(),
        owner=owner,
        tags=tags,
        confidence=confidence,
    )
