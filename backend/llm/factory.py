import os
from dotenv import load_dotenv
from .base import LLMProvider

load_dotenv()

_provider: LLMProvider = None


def get_llm() -> LLMProvider:
    """
    Returns the configured LLM provider (singleton).
    Controlled by the LLM_PROVIDER environment variable.

    Supported values:
      openai     → OpenAIProvider (reads OPENAI_API_KEY)
      anthropic  → AnthropicProvider (reads ANTHROPIC_API_KEY)
      groq       → OpenAIProvider pre-configured for Groq (reads GROQ_API_KEY)
      ollama     → OpenAIProvider pre-configured for local Ollama
    """
    global _provider
    if _provider is None:
        name = os.getenv("LLM_PROVIDER", "openai").lower().strip()

        if name == "anthropic":
            from .anthropic_provider import AnthropicProvider
            _provider = AnthropicProvider()

        elif name == "groq":
            from .openai_provider import OpenAIProvider
            _provider = OpenAIProvider(
                api_key=os.getenv("GROQ_API_KEY"),
                base_url="https://api.groq.com/openai/v1",
                model=os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"),
            )

        elif name == "ollama":
            from .openai_provider import OpenAIProvider
            _provider = OpenAIProvider(
                api_key="ollama",
                base_url="http://localhost:11434/v1",
                model=os.getenv("LLM_MODEL", "llama3.2"),
            )

        else:  # openai or any openai-compatible
            from .openai_provider import OpenAIProvider
            _provider = OpenAIProvider()

    return _provider
