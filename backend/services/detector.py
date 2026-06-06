from dataclasses import dataclass
from typing import List, Tuple

from llm.base import LLMProvider
from services.llm_utils import format_conversation, parse_llm_json


@dataclass
class DetectionResult:
    detected: bool
    confidence: float   # 0.0 – 1.0
    reasoning: str      # one-line explanation


DETECTION_SYSTEM_PROMPT = """You analyse team chat conversations and decide whether a decision is being made or has been reached.

A DECISION is present ONLY when:
- Options or alternatives are compared AND the team reaches a clear resolution
- Someone states a firm conclusion ("let's go with X", "agreed, we'll use Y", "X it is")
- The team explicitly agrees on a direction between competing choices

NOT a decision (detected=false):
- Status updates, standups, or announcements with no choice involved
- Bug investigations or incident triage — even if someone volunteers a next step ("I'll add an index", "I'll check the logs") — unless the team settles a debated choice (e.g. hot-patch vs full release)
- Casual or social conversation
- Exploratory re-debates with NO final agreement (e.g. "should we reconsider microservices?" with brainstorming but no "let's do X")
- Open questions where options are discussed but the team has NOT agreed on one
- Someone proposing a plan without team consensus

Critical rule: volunteering to do follow-up work is NOT a decision. A decision requires explicit team agreement on a CHOICE BETWEEN OPTIONS.

Examples of NOT a decision:
- "should we reconsider microservices?" → team discusses approaches, no one says "let's switch to microservices" → detected=false
- Bug report: "hot-patch or fast-track release?" → team investigates, someone says "I'll fix the index" → no choice settled → detected=false

Respond with JSON only, no other text:
{"detected": true/false, "confidence": 0.0-1.0, "reasoning": "one sentence"}"""

AGREEMENT_PHRASES = [
    "let's go with", "let's do", "let's try", "agreed", "sounds good",
    "my vote is", "+1", "we're going with", "we will use", "it is",
    "perfect", "works for me", "let's start",
]

EXPLORATORY_PHRASES = [
    "should we reconsider", "reconsider", "random thought",
    "what would that look like", "i've been thinking", "worth doing properly if",
]


def _apply_detection_heuristics(
    messages: List[dict],
    detected: bool,
    confidence: float,
    reasoning: str,
) -> Tuple[bool, float, str]:
    text = format_conversation(messages).lower()

    if not detected:
        return detected, confidence, reasoning

    has_agreement = any(phrase in text for phrase in AGREEMENT_PHRASES)
    is_exploratory = any(phrase in text for phrase in EXPLORATORY_PHRASES)

    if is_exploratory and not has_agreement:
        return (
            False,
            confidence,
            "Exploratory debate without team agreement (heuristic override)",
        )

    return detected, confidence, reasoning


async def detect_decision(
    messages: List[dict],
    llm: LLMProvider,
) -> DetectionResult:
    if not messages:
        return DetectionResult(
            detected=False,
            confidence=0.0,
            reasoning="No messages to analyse",
        )

    conversation = format_conversation(messages)
    user_prompt = f"Analyse this conversation:\n\n{conversation}"

    try:
        response = await llm.chat(
            [
                {"role": "system", "content": DETECTION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
        )
    except Exception as e:
        return DetectionResult(
            detected=False,
            confidence=0.0,
            reasoning=f"LLM request failed: {e}",
        )

    parsed = parse_llm_json(response)
    if not parsed:
        return DetectionResult(
            detected=False,
            confidence=0.0,
            reasoning="Could not parse LLM response",
        )

    detected = bool(parsed.get("detected", False))
    try:
        confidence = float(parsed.get("confidence", 0.0))
        confidence = max(0.0, min(1.0, confidence))
    except (TypeError, ValueError):
        confidence = 0.0

    reasoning = str(parsed.get("reasoning", "")).strip() or "No reasoning provided"

    detected, confidence, reasoning = _apply_detection_heuristics(
        messages, detected, confidence, reasoning
    )

    return DetectionResult(
        detected=detected,
        confidence=confidence,
        reasoning=reasoning,
    )
