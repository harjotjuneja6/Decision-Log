import json
import re
from typing import Dict, List, Optional


def format_conversation(messages: List[dict]) -> str:
    """Format message dicts into a readable conversation string."""
    lines = []
    for msg in messages:
        author = msg.get("author", "Unknown")
        content = msg.get("content", "")
        lines.append(f"{author}: {content}")
    return "\n".join(lines)


def parse_llm_json(text: str) -> Optional[dict]:
    """Parse JSON from an LLM response, stripping markdown code fences if present."""
    if not text or not text.strip():
        return None

    cleaned = text.strip()

    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        brace_match = re.search(r"\{[\s\S]*\}", cleaned)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                return None
        return None
