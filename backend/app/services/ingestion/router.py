from app.services.ingestion.classifier import MediaClassifier, MediaType
from app.services.ingestion.processors.base import BaseMediaProcessor, NormalizedCommunityRecord

class InputRouter:
    def __init__(self, processors: dict[MediaType, BaseMediaProcessor]):
        self.processors = processors

    async def route_and_process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        media_type = MediaClassifier.classify(filename=filename, mime_type=mime_type)
        
        processor = self.processors.get(media_type)
        if not processor:
            # Fallback to TextProcessor or PDFProcessor if unknown? Let's fallback to TextProcessor
            processor = self.processors.get(MediaType.TEXT)
            if not processor:
                raise ValueError(f"No processor available for media type {media_type}")

        return await processor.process(content=content, mime_type=mime_type, filename=filename)
