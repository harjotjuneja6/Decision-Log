import os
from typing import List
from openai import AsyncOpenAI
from .base import LLMProvider


class OpenAIProvider(LLMProvider):
    """
    Works with OpenAI and any OpenAI-compatible API:
      - OpenAI          → set OPENAI_API_KEY
      - Azure OpenAI    → set OPENAI_API_KEY + OPENAI_BASE_URL
      - Groq            → set OPENAI_API_KEY + OPENAI_BASE_URL=https://api.groq.com/openai/v1
      - Ollama (local)  → set OPENAI_BASE_URL=http://localhost:11434/v1, OPENAI_API_KEY=ollama
    """

    def __init__(self, api_key: str = None, base_url: str = None, model: str = None):
        self.client = AsyncOpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url or os.getenv("OPENAI_BASE_URL") or None,
        )
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o")
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

    async def chat(
        self,
        messages: List[dict],
        temperature: float = 0.3,
        max_tokens: int = 1000,
    ) -> str:
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return response.choices[0].message.content

    async def embed(self, text: str) -> List[float]:
        response = await self.client.embeddings.create(
            model=self.embedding_model,
            input=text,
        )
        return response.data[0].embedding

    @property
    def supports_embeddings(self) -> bool:
        return True
