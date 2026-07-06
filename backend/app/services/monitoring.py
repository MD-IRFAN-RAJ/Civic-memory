from __future__ import annotations

from abc import ABC, abstractmethod
import json
import logging

logger = logging.getLogger("civic_memory.monitoring")


class MonitoringService(ABC):
    """Abstract Base Class for publishing system performance metrics."""

    @abstractmethod
    def record_api_latency(self, method: str, path: str, latency_ms: float) -> None:
        """Record the roundtrip HTTP latency of an API request."""
        pass

    @abstractmethod
    def record_upload_failure(self, filename: str, reason: str) -> None:
        """Increment count of failed community record file uploads."""
        pass

    @abstractmethod
    def record_ocr_failure(self, processor_type: str, reason: str) -> None:
        """Increment count of failed Document OCR or layout parse operations."""
        pass

    @abstractmethod
    def record_ai_latency(self, model_name: str, latency_ms: float) -> None:
        """Record Vertex AI API response latency."""
        pass

    @abstractmethod
    def record_embedding_generation(self, chunk_count: int, dimensions: int) -> None:
        """Record vector embedding chunk counts generated."""
        pass

    @abstractmethod
    def record_token_usage(self, model_name: str, tokens: int) -> None:
        """Record token footprints consumed by Gemini/Vertex AI calls."""
        pass

    @abstractmethod
    def record_storage_operation(self, op_type: str, bytes_count: int) -> None:
        """Record storage byte counts read or written (GCS/local)."""
        pass

    @abstractmethod
    def record_auth_failure(self, email: str | None, reason: str) -> None:
        """Increment count of failed authentication or access attempts."""
        pass


class LocalMonitoringService(MonitoringService):
    """Local monitoring service that logs metrics as structured JSON for inspection."""

    def record_api_latency(self, method: str, path: str, latency_ms: float) -> None:
        self._log_metric("api_latency", latency_ms, {"method": method, "path": path})

    def record_upload_failure(self, filename: str, reason: str) -> None:
        self._log_metric("upload_failure", 1, {"filename": filename, "reason": reason})

    def record_ocr_failure(self, processor_type: str, reason: str) -> None:
        self._log_metric("ocr_failure", 1, {"processor_type": processor_type, "reason": reason})

    def record_ai_latency(self, model_name: str, latency_ms: float) -> None:
        self._log_metric("ai_latency", latency_ms, {"model_name": model_name})

    def record_embedding_generation(self, chunk_count: int, dimensions: int) -> None:
        self._log_metric("embeddings_chunks", chunk_count, {"dimensions": dimensions})

    def record_token_usage(self, model_name: str, tokens: int) -> None:
        self._log_metric("token_usage", tokens, {"model_name": model_name})

    def record_storage_operation(self, op_type: str, bytes_count: int) -> None:
        self._log_metric("storage_bytes", bytes_count, {"op_type": op_type})

    def record_auth_failure(self, email: str | None, reason: str) -> None:
        self._log_metric("auth_failure", 1, {"email": email, "reason": reason})

    def _log_metric(self, name: str, value: float, labels: dict) -> None:
        payload = {
            "event": "metric_recorded",
            "metric_name": name,
            "metric_value": value,
            "labels": labels,
        }
        logger.info(json.dumps(payload))
