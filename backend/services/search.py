import os
import re
from typing import List

from llm.base import LLMProvider
from services.llm_utils import parse_llm_json

SEARCH_RELEVANCE_THRESHOLD = float(os.getenv("SEARCH_RELEVANCE_THRESHOLD", "0.2"))
PREFILTER_TOP_N = 12

QUERY_EXPANSIONS = {
    "authentication": ["jwt", "auth", "token", "session", "oauth", "login"],
    "auth": ["jwt", "authentication", "token", "session"],
    "deployment": ["ecs", "kubernetes", "k8s", "deploy", "hosting", "infrastructure", "aws"],
    "database": ["postgresql", "postgres", "mongo", "mysql", "sql"],
    "microservices": ["monolith", "architecture", "services"],
    "sprint": ["sprint", "cadence", "iteration", "agile"],
}

SEARCH_SYSTEM_PROMPT = """You rank prior team decisions by relevance to a search query.

Respond with JSON only, no other text:
{"results": [{"index": 1, "relevance": 0.0-1.0}, ...]}

Rules:
- Return up to 5 most relevant decisions, ordered by relevance (highest first)
- Use the numeric index from the list (1, 2, 3...) — NOT UUIDs
- relevance: 0.0 = unrelated, 1.0 = perfect match
- Only include decisions with relevance > 0.2
- Match by MEANING, not just shared words (e.g. "authentication" means JWT/auth decisions, NOT unrelated decisions that mention auth in passing)
- Return empty results array if nothing is relevant"""


def _expand_query_words(query: str) -> List[str]:
    words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 2]
    expanded = set(words)
    for w in words:
        for syn in QUERY_EXPANSIONS.get(w, []):
            expanded.add(syn)
    return list(expanded)


def _decision_search_text(d: dict) -> str:
    parts = [
        d.get("decision_text", ""),
        d.get("context", ""),
        d.get("rationale", ""),
        " ".join(d.get("tags") or []),
        " ".join(d.get("alternatives") or []),
    ]
    return " ".join(parts).lower()


def _keyword_score(query: str, d: dict) -> float:
    words = _expand_query_words(query)
    if not words:
        return 0.0

    decision_text = d.get("decision_text", "").lower()
    tags = " ".join(d.get("tags") or []).lower()
    context = (d.get("context") or "").lower()
    rationale = (d.get("rationale") or "").lower()

    score = 0.0
    for w in words:
        if w in decision_text:
            score += 3.0
        elif w in tags:
            score += 2.0
        elif w in context:
            score += 1.0
        elif w in rationale:
            score += 0.5

    max_possible = len(words) * 3.0
    return score / max_possible if max_possible > 0 else 0.0


def _keyword_prefilter(query: str, decisions: List[dict], top_n: int = PREFILTER_TOP_N) -> List[dict]:
    scored = [( _keyword_score(query, d), d) for d in decisions]
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [d for score, d in scored if score > 0.05][:top_n]
    return top if top else [d for _, d in scored[:top_n]]


def _format_decision_line(index: int, d: dict) -> str:
    tags = ", ".join(d.get("tags") or [])
    parts = [f"{index}. {d.get('decision_text', '')}"]
    if d.get("context"):
        parts.append(f"   context: {d['context'][:150]}")
    if d.get("rationale"):
        parts.append(f"   rationale: {d['rationale'][:150]}")
    if tags:
        parts.append(f"   tags: {tags}")
    return "\n".join(parts)


def _attach_relevance(decision: dict, llm_relevance: float, query: str) -> dict:
    result = dict(decision)
    keyword_rel = _keyword_score(query, decision)
    result["_relevance"] = max(llm_relevance, keyword_rel)
    result["_keyword_relevance"] = keyword_rel
    return result


async def search_decisions(
    query: str,
    decisions: List[dict],
    llm: LLMProvider,
) -> List[dict]:
    if not query.strip() or not decisions:
        return []

    candidates = _keyword_prefilter(query, decisions)
    index_map = {i + 1: d for i, d in enumerate(candidates)}

    decision_lines = [_format_decision_line(i, d) for i, d in index_map.items()]
    decisions_text = "\n\n".join(decision_lines)

    user_prompt = (
        f"Query: {query}\n\n"
        f"Decisions:\n{decisions_text}\n\n"
        "Return the most relevant decision indices with relevance scores."
    )

    try:
        response = await llm.chat(
            [
                {"role": "system", "content": SEARCH_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=500,
        )
    except Exception:
        return _fallback_keyword_rank(query, candidates)

    parsed = parse_llm_json(response)
    if not parsed or not isinstance(parsed.get("results"), list):
        return _fallback_keyword_rank(query, candidates)

    ranked = []
    for item in parsed["results"]:
        if not isinstance(item, dict):
            continue

        raw_idx = item.get("index") or item.get("id")
        try:
            idx = int(raw_idx)
        except (TypeError, ValueError):
            if isinstance(raw_idx, str):
                matches = [k for k, v in index_map.items() if v["id"] == raw_idx]
                if not matches:
                    continue
                idx = matches[0]
            else:
                continue

        if idx not in index_map:
            continue

        try:
            llm_relevance = float(item.get("relevance", 0.0))
        except (TypeError, ValueError):
            continue

        result = _attach_relevance(index_map[idx], llm_relevance, query)
        if result["_relevance"] <= SEARCH_RELEVANCE_THRESHOLD:
            continue
        ranked.append(result)

    ranked.sort(key=lambda x: x.get("_relevance", 0.0), reverse=True)
    return ranked if ranked else _fallback_keyword_rank(query, candidates)


def _fallback_keyword_rank(query: str, decisions: List[dict]) -> List[dict]:
    scored = []
    for d in decisions:
        kw = _keyword_score(query, d)
        if kw > 0.05:
            result = dict(d)
            result["_relevance"] = kw
            result["_keyword_relevance"] = kw
            scored.append(result)

    scored.sort(key=lambda x: x.get("_relevance", 0.0), reverse=True)
    return scored[:5]


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Cosine similarity between two equal-length vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = sum(x ** 2 for x in a) ** 0.5
    mag_b = sum(x ** 2 for x in b) ** 0.5
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)
