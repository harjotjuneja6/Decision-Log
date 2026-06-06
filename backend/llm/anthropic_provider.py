import os
from typing import List
import anthropic
from .base import LLMProvider


class AnthropicProvider(LLMProvider):
    """
    Uses Anthropic Claude models.
    Set ANTHROPIC_API_KEY and LLM_MODEL (e.g. claude-3-5-sonnet-20241022).

    Note: Anthropic does not provide a general embeddings API.
    search.py should use the LLM-based ranking path when this provider is active.
    """

    def __init__(self):
        self.client = anthropic.AsyncAnthropic(
            api_key=os.getenv("ANTHROPIC_API_KEY"),
        )
        self.model = os.getenv("LLM_MODEL", "claude-3-5-sonnet-20241022")

    async def chat(
        self,
        messages: List[dict],
        temperature: float = 0.3,
        max_tokens: int = 1000,
    ) -> str:
        system_msg = ""
        conversation = []
        for m in messages:
            if m["role"] == "system":
                system_msg = m["content"]
            else:
                conversation.append(m)

        kwargs = dict(
            model=self.model,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=conversation,
        )
        if system_msg:
            kwargs["system"] = system_msg

        response = await self.client.messages.create(**kwargs)
        return response.content[0].text
