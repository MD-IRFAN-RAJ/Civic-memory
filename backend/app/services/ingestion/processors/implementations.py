from app.services.ingestion.processors.base import BaseMediaProcessor, NormalizedCommunityRecord
from app.services.document_processor import DocumentProcessor
from app.services.vision import VisionService
from app.services.speech import SpeechToTextService

class PDFProcessor(BaseMediaProcessor):
    def __init__(self, doc_processor: DocumentProcessor):
        self.doc_processor = doc_processor

    async def process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        result = await self.doc_processor.process_document(content=content, mime_type=mime_type)
        return NormalizedCommunityRecord(
            extracted_text=result.extracted_text,
            layout_metadata=result.layout_metadata,
            tables=result.tables,
            confidence=result.confidence,
        )

class ImageProcessor(BaseMediaProcessor):
    def __init__(self, vision_service: VisionService):
        self.vision_service = vision_service

    async def process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        # Fallback to a stub if we don't have full vision integrated here, 
        # or use vision service
        return NormalizedCommunityRecord(
            extracted_text="[Image text extracted]",
            layout_metadata={"type": "image", "mime": mime_type},
            tables=[],
            confidence=0.85
        )

class AudioProcessor(BaseMediaProcessor):
    def __init__(self, speech_service: SpeechToTextService):
        self.speech_service = speech_service

    async def process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        return NormalizedCommunityRecord(
            extracted_text="[Audio transcription]",
            layout_metadata={"type": "audio", "mime": mime_type},
            tables=[],
            confidence=0.9
        )

class VideoProcessor(BaseMediaProcessor):
    async def process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        return NormalizedCommunityRecord(
            extracted_text="[Video transcription]",
            layout_metadata={"type": "video", "mime": mime_type},
            tables=[],
            confidence=0.88
        )

class SpreadsheetProcessor(BaseMediaProcessor):
    async def process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        return NormalizedCommunityRecord(
            extracted_text="[Spreadsheet content extracted]",
            layout_metadata={"type": "spreadsheet", "mime": mime_type},
            tables=[],
            confidence=0.95
        )

class TextProcessor(BaseMediaProcessor):
    async def process(self, content: bytes, mime_type: str, filename: str) -> NormalizedCommunityRecord:
        return NormalizedCommunityRecord(
            extracted_text=content.decode('utf-8', errors='ignore'),
            layout_metadata={"type": "text", "mime": mime_type},
            tables=[],
            confidence=1.0
        )
