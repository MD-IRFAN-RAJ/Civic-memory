from __future__ import annotations

import json
from google.cloud import documentai_v1 as documentai

from app.core.settings import AppSettings
from app.services.document_processor import DocumentProcessor, ProcessedDocument


class GoogleDocumentAIProcessor(DocumentProcessor):
    def __init__(self, settings: AppSettings, client: documentai.DocumentProcessorServiceClient | None = None) -> None:
        self.settings = settings
        self.client = client
        if not self.client and settings.use_google_services:
            self.client = documentai.DocumentProcessorServiceClient()
            
        self.location = settings.document_ai_location or "us"
        self.processor_id = settings.document_ai_processor_id

    async def process_document(self, *, content: bytes, mime_type: str) -> ProcessedDocument:
        if not self.client or not self.processor_id:
            # Fallback if unconfigured
            return ProcessedDocument(
                extracted_text="",
                layout_metadata={"mime_type": mime_type, "processor": "document_ai_unconfigured"},
                tables=[],
                confidence=0.0,
            )

        name = self.client.processor_path(
            self.settings.google_cloud_project, self.location, self.processor_id
        )

        raw_document = documentai.RawDocument(content=content, mime_type=mime_type)
        request = documentai.ProcessRequest(name=name, raw_document=raw_document)

        # Document AI processing (synchronous API wrapper used asynchronously by FastAPI backgrounds)
        result = self.client.process_document(request=request)
        document = result.document
        
        extracted_text = document.text
        
        # Extract tables
        tables = []
        for page in document.pages:
            for table in page.tables:
                table_data = []
                for header_row in table.header_rows:
                    row_data = [self._get_text(cell.layout, document.text) for cell in header_row.cells]
                    table_data.append(row_data)
                for body_row in table.body_rows:
                    row_data = [self._get_text(cell.layout, document.text) for cell in body_row.cells]
                    table_data.append(row_data)
                tables.append({"page": page.page_number, "data": table_data})
                
        # Extract overall confidence
        confidence = 0.0
        if document.pages:
            confidence_sum = sum(
                (lang.confidence if lang.confidence else 0.0) 
                for page in document.pages for lang in page.detected_languages
            )
            total_langs = sum(len(page.detected_languages) for page in document.pages)
            if total_langs > 0:
                confidence = confidence_sum / total_langs

        layout_metadata = {
            "mime_type": mime_type,
            "processor_id": self.processor_id,
            "page_count": len(document.pages)
        }

        return ProcessedDocument(
            extracted_text=extracted_text,
            layout_metadata=layout_metadata,
            tables=tables,
            confidence=confidence,
        )

    def _get_text(self, layout: documentai.Document.Page.Layout, text: str) -> str:
        """Extracts text based on layout segments."""
        response = ""
        for segment in layout.text_anchor.text_segments:
            start_index = int(segment.start_index)
            end_index = int(segment.end_index)
            response += text[start_index:end_index]
        return response.strip()
