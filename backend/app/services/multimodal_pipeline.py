from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import re

from app.schemas import KnowledgeObject, SourceType
from app.services.ai_provider import AIProvider


@dataclass
class ProcessedMedia:
    normalized_text: str
    media_type: str
    metadata: dict[str, object]


class MediaProcessor(ABC):
    @abstractmethod
    async def process(self, text: str, metadata: dict[str, object]) -> ProcessedMedia:
        raise NotImplementedError


class PDFProcessor(MediaProcessor):
    async def process(self, text: str, metadata: dict[str, object]) -> ProcessedMedia:
        normalized = re.sub(r"\s+", " ", text).strip()
        return ProcessedMedia(normalized_text=normalized, media_type="pdf", metadata=metadata)


class AudioProcessor(MediaProcessor):
    async def process(self, text: str, metadata: dict[str, object]) -> ProcessedMedia:
        normalized = re.sub(r"\s+", " ", text).strip()
        metadata = {**metadata, "audio_processed": True}
        return ProcessedMedia(normalized_text=normalized, media_type="audio", metadata=metadata)


class VisionProcessor(MediaProcessor):
    async def process(self, text: str, metadata: dict[str, object]) -> ProcessedMedia:
        normalized = re.sub(r"\s+", " ", text).strip()
        metadata = {**metadata, "vision_processed": True}
        return ProcessedMedia(normalized_text=normalized, media_type="image", metadata=metadata)


class SpreadsheetProcessor(MediaProcessor):
    async def process(self, text: str, metadata: dict[str, object]) -> ProcessedMedia:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        flattened = " | ".join(lines)
        metadata = {**metadata, "rows": len(lines)}
        return ProcessedMedia(normalized_text=flattened, media_type="csv", metadata=metadata)


class TextProcessor(MediaProcessor):
    async def process(self, text: str, metadata: dict[str, object]) -> ProcessedMedia:
        normalized = re.sub(r"\s+", " ", text).strip()
        return ProcessedMedia(normalized_text=normalized, media_type="text", metadata=metadata)


class MediaClassifier:
    def classify(self, source_type: SourceType) -> str:
        if source_type == SourceType.PDF:
            return "pdf"
        if source_type in {SourceType.AUDIO, SourceType.VIDEO}:
            return "audio"
        if source_type == SourceType.IMAGE:
            return "image"
        if source_type in {SourceType.CSV, SourceType.GOOGLE_FORM}:
            return "csv"
        return "text"


class MultimodalPipeline:
    def __init__(self, provider: AIProvider) -> None:
        self.provider = provider
        self.classifier = MediaClassifier()
        self.processors: dict[str, MediaProcessor] = {
            "pdf": PDFProcessor(),
            "audio": AudioProcessor(),
            "image": VisionProcessor(),
            "csv": SpreadsheetProcessor(),
            "text": TextProcessor(),
        }

    async def run(
        self,
        source_type: SourceType,
        raw_content: str,
        metadata: dict[str, object],
        max_objects_per_type: int = 3,
    ) -> tuple[ProcessedMedia, list[KnowledgeObject]]:
        media_type = self.classifier.classify(source_type)
        processor = self.processors[media_type]
        processed = await processor.process(raw_content, metadata)
        knowledge = self.provider.extract_knowledge(processed.normalized_text, max_objects_per_type=max_objects_per_type)
        return processed, knowledge
