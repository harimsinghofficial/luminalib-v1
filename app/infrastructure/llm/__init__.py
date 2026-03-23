"""LLM backend factory — returns the correct provider based on config."""

from app.config import settings
from app.core.interfaces.llm import LLMProvider


def get_llm_provider() -> LLMProvider:
    """Instantiate the configured LLM backend."""
    if settings.llm_backend == "openai":
        from app.infrastructure.llm.openai import OpenAIProvider

        return OpenAIProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
        )

    from app.infrastructure.llm.ollama import OllamaProvider

    return OllamaProvider(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
    )
