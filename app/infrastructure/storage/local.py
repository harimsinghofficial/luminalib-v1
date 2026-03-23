"""Local-disk implementation of StorageProvider."""

import os
import uuid
from pathlib import Path

import aiofiles  # type: ignore[import-untyped]

from app.core.interfaces.storage import StorageProvider


class LocalStorageProvider(StorageProvider):
    """Store files on the local filesystem under *base_path*."""

    def __init__(self, base_path: str) -> None:
        self._base = Path(base_path)
        self._base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        return self._base / key

    async def save(self, filename: str, content: bytes) -> str:
        ext = Path(filename).suffix or ".bin"
        key = f"{uuid.uuid4().hex}{ext}"
        async with aiofiles.open(self._path(key), "wb") as f:
            await f.write(content)
        return key

    async def load(self, key: str) -> bytes:
        async with aiofiles.open(self._path(key), "rb") as f:
            return await f.read()

    async def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            os.remove(path)

    async def exists(self, key: str) -> bool:
        return self._path(key).exists()
