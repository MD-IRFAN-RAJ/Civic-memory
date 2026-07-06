from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from uuid import uuid4


class StorageProvider(ABC):
    @abstractmethod
    async def upload_file(self, *, filename: str, content: bytes, content_type: str | None = None) -> dict:
        raise NotImplementedError

    @abstractmethod
    async def download_file(self, *, path: str) -> bytes:
        raise NotImplementedError

    @abstractmethod
    async def delete_file(self, *, path: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def generate_signed_url(self, *, path: str, expires_in_seconds: int = 900) -> str:
        raise NotImplementedError


class LocalStorageProvider(StorageProvider):
    def __init__(self, upload_dir: str = "uploads") -> None:
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def upload_file(self, *, filename: str, content: bytes, content_type: str | None = None) -> dict:
        suffix = Path(filename).suffix or ".bin"
        object_name = f"{uuid4().hex}{suffix}"
        destination = self.upload_dir / object_name
        destination.write_bytes(content)
        return {
            "path": str(destination),
            "url": None,
            "metadata": {"provider": "local", "object_name": object_name, "content_type": content_type},
        }

    async def download_file(self, *, path: str) -> bytes:
        return Path(path).read_bytes()

    async def delete_file(self, *, path: str) -> None:
        Path(path).unlink(missing_ok=True)

    async def generate_signed_url(self, *, path: str, expires_in_seconds: int = 900) -> str:
        # Local provider has no signed URL concept; return filesystem path.
        return path
