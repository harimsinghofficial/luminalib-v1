"""Abstract interface for file storage — swap local disk / S3 via config."""

from abc import ABC, abstractmethod


class StorageProvider(ABC):
    """Contract every storage backend must satisfy."""

    @abstractmethod
    async def save(self, filename: str, content: bytes) -> str:
        """Persist *content* under *filename* and return a retrieval key."""
        ...

    @abstractmethod
    async def load(self, key: str) -> bytes:
        """Return the raw bytes previously stored under *key*."""
        ...

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Remove the object identified by *key*."""
        ...

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Return True when an object with *key* is present."""
        ...
