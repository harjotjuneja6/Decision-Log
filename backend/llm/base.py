from abc import ABC, abstractmethod
from typing import List


class LLMProvider(ABC):
    """
    Abstract interface for LLM providers.
    All providers must implement `chat()`.
    Providers that support embeddings should also override `embed()`.
    """

    @abstractmethod
    async def chat(
        self,
        messages: List[dict],
        temperature: float = 0.3,
        max_tokens: int = 1000,
    ) -> str:
        """
        Send a list of messages and return the model's response as a string.

        messages format:
            [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user",   "content": "What should we do?"},
            ]
        """
        ...

    async def embed(self, text: str) -> List[float]:
        """
        Return a vector embedding for the given text.
        Override this if your provider supports embeddings.
        Raises NotImplementedError by default — use keyword search as fallback.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not support embeddings. "
            "Use the LLM-based search path in search.py instead."
        )

    @property
    def supports_embeddings(self) -> bool:
        return False
