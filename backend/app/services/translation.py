from __future__ import annotations

from abc import ABC, abstractmethod


class TranslationService(ABC):
    @abstractmethod
    async def translate_text(self, text: str, target_language: str) -> dict:
        raise NotImplementedError


class LocalTranslationService(TranslationService):
    async def translate_text(self, text: str, target_language: str) -> dict:
        return {
            "translated_text": text,
            "target_language": target_language,
            "metadata": {"provider": "local", "original_text": text},
        }
