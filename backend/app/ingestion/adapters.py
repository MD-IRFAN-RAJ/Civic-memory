from __future__ import annotations

from datetime import datetime
from email import message_from_string
import re
from urllib.parse import urlparse

from app.ingestion.base import AdaptedRecord, AdapterInput, BaseIngestionAdapter
from app.schemas import SourceType


class _BaseStructuredAdapter(BaseIngestionAdapter):
    source_type: SourceType

    def _build(self, payload: AdapterInput, confidence: float = 0.78) -> AdaptedRecord:
        title = payload.title or f"{self.source_type.value} source"
        return AdaptedRecord(
            source_type=self.source_type,
            title=title,
            raw_content=payload.raw_content.strip(),
            source_metadata={"adapter": self.__class__.__name__, **payload.metadata},
            attachments=payload.metadata.get("attachments", []),
            confidence=confidence,
            timestamp=datetime.utcnow(),
        )


class PDFAdapter(_BaseStructuredAdapter):
    source_type = SourceType.PDF

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        return self._build(payload, confidence=0.82)


class ImageAdapter(_BaseStructuredAdapter):
    source_type = SourceType.IMAGE

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        payload.metadata.setdefault("vision_mode", "ocr")
        return self._build(payload, confidence=0.72)


class AudioAdapter(_BaseStructuredAdapter):
    source_type = SourceType.AUDIO

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        payload.metadata.setdefault("transcript_mode", "speech_to_text")
        return self._build(payload, confidence=0.7)


class CSVAdapter(_BaseStructuredAdapter):
    source_type = SourceType.CSV

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        line_count = len([line for line in payload.raw_content.splitlines() if line.strip()])
        payload.metadata.setdefault("row_count_estimate", max(0, line_count - 1))
        return self._build(payload, confidence=0.86)


class WhatsAppAdapter(_BaseStructuredAdapter):
    source_type = SourceType.WHATSAPP

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        messages = len(re.findall(r"\d{1,2}/\d{1,2}/\d{2,4}.*,", payload.raw_content))
        payload.metadata.setdefault("message_count_estimate", messages)
        return self._build(payload, confidence=0.74)


class EmailAdapter(_BaseStructuredAdapter):
    source_type = SourceType.EMAIL

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        parsed = message_from_string(payload.raw_content)
        payload.metadata.setdefault("subject", parsed.get("Subject", ""))
        payload.metadata.setdefault("from", parsed.get("From", ""))
        return self._build(payload, confidence=0.84)


class WebsiteAdapter(_BaseStructuredAdapter):
    source_type = SourceType.WEBSITE

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        url = payload.metadata.get("url")
        if isinstance(url, str) and url:
            parsed = urlparse(url)
            payload.metadata.setdefault("domain", parsed.netloc)
        return self._build(payload, confidence=0.8)


class TextAdapter(_BaseStructuredAdapter):
    source_type = SourceType.TEXT

    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        return self._build(payload, confidence=0.8)


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[SourceType, BaseIngestionAdapter] = {
            SourceType.PDF: PDFAdapter(),
            SourceType.IMAGE: ImageAdapter(),
            SourceType.AUDIO: AudioAdapter(),
            SourceType.CSV: CSVAdapter(),
            SourceType.WHATSAPP: WhatsAppAdapter(),
            SourceType.EMAIL: EmailAdapter(),
            SourceType.WEBSITE: WebsiteAdapter(),
            SourceType.GOOGLE_FORM: CSVAdapter(),
            SourceType.VIDEO: AudioAdapter(),
            SourceType.TEXT: TextAdapter(),
        }

    def get(self, source_type: SourceType) -> BaseIngestionAdapter:
        return self._adapters[source_type]
