from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.schemas import SourceType


@dataclass
class AdaptedRecord:
    source_type: SourceType
    title: str
    raw_content: str
    source_metadata: dict[str, Any]
    attachments: list[dict[str, Any]]
    confidence: float
    timestamp: datetime


@dataclass
class AdapterInput:
    source_type: SourceType
    raw_content: str
    title: str | None
    metadata: dict[str, Any]


class BaseIngestionAdapter(ABC):
    source_type: SourceType

    @abstractmethod
    async def adapt(self, payload: AdapterInput) -> AdaptedRecord:
        raise NotImplementedError
