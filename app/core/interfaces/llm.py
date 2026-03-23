"""Abstract interface for LLM providers — swap Ollama / OpenAI via config."""

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Contract every LLM backend must satisfy."""

    @abstractmethod
    async def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """Send *prompt* (with optional *system_prompt*) and return the text response."""
        ...
