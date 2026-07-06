from __future__ import annotations

from abc import ABC, abstractmethod
import logging

logger = logging.getLogger(__name__)


class MessagingService(ABC):
    @abstractmethod
    async def publish_json(self, payload: dict) -> None:
        raise NotImplementedError


class LocalMessagingService(MessagingService):
    async def publish_json(self, payload: dict) -> None:
        logger.info(f"[LocalMessagingService] Publishing payload: {payload}")
