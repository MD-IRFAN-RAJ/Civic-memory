from abc import ABC, abstractmethod
from pydantic import BaseModel, Field

class NormalizedCommunityRecord(BaseModel):
    extracted_text: str | None = None
    layout_metadata: dict | None = None
    tables: list | None = None
    confidence: float | None = None

class BaseMediaProcessor(ABC):
    @abstractmethod
    async def process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        """Processes the raw bytes and returns normalized metadata for CommunityRecord."""
        raise NotImplementedError
