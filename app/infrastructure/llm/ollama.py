"""Ollama (local Llama 3) implementation of LLMProvider."""

import logging

import httpx

from app.core.interfaces.llm import LLMProvider

logger = logging.getLogger(__name__)


class OllamaProvider(LLMProvider):
    """Talk to a local Ollama instance running Llama 3 (or any supported model)."""

    def __init__(self, base_url: str, model: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model

    async def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        payload: dict = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
        }
        if system_prompt:
            payload["system"] = system_prompt

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                resp = await client.post(
                    f"{self._base_url}/api/generate",
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                return data.get("response", "")
            except (httpx.HTTPError, httpx.ConnectError, Exception) as exc:
                logger.warning("Ollama not available: %s", exc)
                return ""
