import os
import re
from typing import List, Optional

from llm.base import LLMProvider
from services.llm_utils import format_conversation, parse_llm_json
from services.search import search_decisions, _keyword_score

SURFACING_THRESHOLD = float(os.getenv("SURFACING_THRESHOLD", "0.82"))
KEYWORD_SURFACING_THRESHOLD = 0.52
# Near-perfect single-term match usually means the team is making that decision fresh, not re-debating
PERFECT_MATCH_SUPPRESS = 0.99

TOPIC_SYSTEM_PROMPT = """Summarise the main topic of this team conversation in 3-5 words.

Respond with JSON only:
{"topic": "short topic phrase"}"""

CONFIRM_SYSTEM_PROMPT = """Does this prior decision strongly relate to the current conversation topic?

Respond with JSON only:
{"related": true/false, "relevance": 0.0-1.0}"""

_NON_DEBATE_TOPICS = {
    "standup", "stand-up", "status update", "async standup", "daily standup",
    "bug investigation", "incident triage", "casual chat", "weekend plans",
}

_STANDUP_INDICATORS = [
    "yesterday:", "today:", "no blockers", "async standup", "quick async standup",
    "morning everyone",
]


def _is_standup(text: str) -> bool:
    return sum(1 for marker in _STANDUP_INDICATORS if marker in text) >= 2


def _extract_key_terms(recent_messages: List[dict]) -> str:
    """Build a search query from domain terms in the conversation."""
    text = format_conversation(recent_messages).lower()

    if _is_standup(text):
        return ""

    if "microservice" in text:
        return "microservices monolith architecture"

    terms = re.findall(
        r"\b(postgres|postgresql|mongo|mysql|jwt|sessions|session|ecs|kubernetes|k8s|"
        r"sprint|sprints|fargate|database|datadog|grafana|tailwind|pagerduty|auth)\b",
        text,
    )

    if "auth service" in text or "microservice" in text:
        terms = [t for t in terms if t != "auth"]

    # Drop passing single mentions of infra terms (e.g. standup aside about k8s research)
    filtered = []
    for term in dict.fromkeys(terms):
        count = len(re.findall(rf"\b{re.escape(term)}\b", text))
        if term in ("k8s", "ecs", "kubernetes", "fargate") and count == 1:
            if not re.search(rf"\b{re.escape(term)}\b.*\bor\b|\bor\b.*\b{re.escape(term)}\b", text):
                continue
        filtered.append(term)

    # Infer database topic when DB names appear but "database" was in an earlier message
    if any(t in filtered for t in ("postgres", "postgresql", "mongo", "mysql")):
        filtered.append("database")

    return " ".join(dict.fromkeys(filtered))


def _best_keyword_match(query: str, decisions: List[dict]) -> Optional[dict]:
    if not query.strip():
        return None

    best_score = 0.0
    best_decision = None
    for d in decisions:
        score = _keyword_score(query, d)
        if score > best_score:
            best_score = score
            best_decision = d

    if not best_decision or best_score < KEYWORD_SURFACING_THRESHOLD:
        return None

    # Perfect match on a single domain term → team is likely deciding it fresh, not re-debating
    if best_score >= PERFECT_MATCH_SUPPRESS:
        return None

    result = dict(best_decision)
    result["_relevance"] = best_score
    result["_keyword_relevance"] = best_score
    return result


async def _extract_topic(conversation: str, llm: LLMProvider) -> Optional[str]:
    try:
        response = await llm.chat(
            [
                {"role": "system", "content": TOPIC_SYSTEM_PROMPT},
                {"role": "user", "content": f"Conversation:\n{conversation}"},
            ],
            temperature=0.1,
            max_tokens=80,
        )
    except Exception:
        return None

    parsed = parse_llm_json(response)
    if not parsed:
        return None

    topic = str(parsed.get("topic", "")).strip()
    if not topic:
        return None

    topic_lower = topic.lower()
    if any(marker in topic_lower for marker in _NON_DEBATE_TOPICS):
        return None

    return topic


async def find_related_decision(
    recent_messages: List[dict],
    confirmed_decisions: List[dict],
    llm: LLMProvider,
) -> Optional[dict]:
    if not confirmed_decisions or not recent_messages:
        return None

    conversation = format_conversation(recent_messages)

    if _is_standup(conversation.lower()):
        return None

    key_query = _extract_key_terms(recent_messages)

    # Path 1: keyword match on extracted domain terms (most reliable for Ollama)
    keyword_match = _best_keyword_match(key_query, confirmed_decisions)
    if keyword_match:
        return keyword_match

    # Path 2: topic extraction + search (only when keyword path finds nothing)
    topic = await _extract_topic(conversation, llm)
    if topic:
        results = await search_decisions(topic, confirmed_decisions, llm)
        if results:
            top = results[0]
            rel = top.get("_relevance", 0.0)
            kw_rel = top.get("_keyword_relevance", _keyword_score(topic, top))

            if rel >= SURFACING_THRESHOLD or kw_rel >= KEYWORD_SURFACING_THRESHOLD:
                return top

            if rel >= 0.4 or kw_rel >= 0.4:
                confirmed_score = await _confirm_related(conversation, top, llm)
                if confirmed_score >= SURFACING_THRESHOLD:
                    top["_relevance"] = confirmed_score
                    return top

    return None


async def _confirm_related(
    conversation: str,
    decision: dict,
    llm: LLMProvider,
) -> float:
    user_prompt = (
        f"Current conversation:\n{conversation}\n\n"
        f"Prior decision:\n{decision.get('decision_text', '')}\n"
        f"Context: {decision.get('context', '')}"
    )

    try:
        response = await llm.chat(
            [
                {"role": "system", "content": CONFIRM_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=100,
        )
    except Exception:
        return 0.0

    parsed = parse_llm_json(response)
    if not parsed or not parsed.get("related", False):
        return 0.0

    try:
        return float(parsed.get("relevance", 0.0))
    except (TypeError, ValueError):
        return 0.0
