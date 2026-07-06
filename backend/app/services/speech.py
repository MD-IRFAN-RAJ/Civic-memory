from __future__ import annotations

from abc import ABC, abstractmethod


class SpeechToTextService(ABC):
    @abstractmethod
    async def transcribe_audio(self, content: bytes, language_code: str = "en-US") -> dict:
        raise NotImplementedError


class LocalSpeechToTextService(SpeechToTextService):
    async def transcribe_audio(self, content: bytes, language_code: str = "en-US") -> dict:
        return {
            "transcript": "Local transcription placeholder",
            "language_code": language_code,
            "confidence": 1.0,
            "metadata": {"provider": "local"},
        }
