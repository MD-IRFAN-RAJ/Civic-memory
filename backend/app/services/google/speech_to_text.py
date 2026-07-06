from __future__ import annotations

from app.services.speech import SpeechToTextService


class GoogleSpeechToTextService(SpeechToTextService):
    def __init__(self, client: object | None) -> None:
        self.client = client

    async def transcribe_audio(self, content: bytes, language_code: str = "en-US") -> dict:
        # Architecture placeholder: invoke Google Cloud Speech-to-Text API here.
        return {
            "transcript": "",
            "language_code": language_code,
            "confidence": 0.0,
            "metadata": {"provider": "speech_to_text_api"},
        }
