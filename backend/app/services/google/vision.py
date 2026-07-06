from __future__ import annotations

from app.services.vision import VisionService


class GoogleVisionService(VisionService):
    def __init__(self, client: object | None) -> None:
        self.client = client

    async def analyze_image(self, content: bytes) -> dict:
        # Architecture placeholder: invoke Google Cloud Vision API here.
        return {
            "text": "",
            "labels": [],
            "confidence": 0.0,
            "metadata": {"provider": "vision_api"},
        }
