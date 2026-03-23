"""Abstract interfaces that define swappable infrastructure contracts."""

from app.core.interfaces.llm import LLMProvider
from app.core.interfaces.storage import StorageProvider

__all__ = ["LLMProvider", "StorageProvider"]
