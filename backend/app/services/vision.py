from __future__ import annotations

from abc import ABC, abstractmethod


class VisionService(ABC):
    @abstractmethod
    async def analyze_image(self, content: bytes) -> dict:
        raise NotImplementedError


class LocalVisionService(VisionService):
    async def analyze_image(self, content: bytes) -> dict:
        return {
            "text": "Local image analysis placeholder",
            "labels": ["local", "mock"],
            "confidence": 1.0,
            "metadata": {"provider": "local"},
        }
