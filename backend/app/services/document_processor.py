from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ProcessedDocument:
    extracted_text: str
    layout_metadata: dict
    tables: list[dict]
    confidence: float


class DocumentProcessor(ABC):
    @abstractmethod
    async def process_document(self, *, content: bytes, mime_type: str) -> ProcessedDocument:
        raise NotImplementedError


class LocalDocumentProcessor(DocumentProcessor):
    async def process_document(self, *, content: bytes, mime_type: str) -> ProcessedDocument:
        return ProcessedDocument(
            extracted_text="",
            layout_metadata={"processor": "local", "mime_type": mime_type},
            tables=[],
            confidence=0.0,
        )
