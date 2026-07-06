from __future__ import annotations

import asyncio
import logging
import time
from app.core.settings import AppSettings
from app.services.monitoring import MonitoringService

try:
    from google.cloud import monitoring_v3
except ImportError:
    monitoring_v3 = None

logger = logging.getLogger(__name__)


class GoogleCloudMonitoringService(MonitoringService):
    """Production GCP monitoring service submitting custom metrics to Operations Suite."""

    def __init__(self, settings: AppSettings, client: object | None) -> None:
        self.settings = settings
        self.client = client  # Expects monitoring_v3.MetricServiceClient

    def record_api_latency(self, method: str, path: str, latency_ms: float) -> None:
        self._write_metric("api/latency", latency_ms, {"method": method, "path": path})

    def record_upload_failure(self, filename: str, reason: str) -> None:
        self._write_metric("upload/failures", 1.0, {"filename": filename, "reason": reason})

    def record_ocr_failure(self, processor_type: str, reason: str) -> None:
        self._write_metric("ocr/failures", 1.0, {"processor_type": processor_type, "reason": reason})

    def record_ai_latency(self, model_name: str, latency_ms: float) -> None:
        self._write_metric("ai/latency", latency_ms, {"model_name": model_name})

    def record_embedding_generation(self, chunk_count: int, dimensions: int) -> None:
        self._write_metric("embeddings/chunks", float(chunk_count), {"dimensions": str(dimensions)})

    def record_token_usage(self, model_name: str, tokens: int) -> None:
        self._write_metric("tokens/usage", float(tokens), {"model_name": model_name})

    def record_storage_operation(self, op_type: str, bytes_count: int) -> None:
        self._write_metric("storage/bytes", float(bytes_count), {"op_type": op_type})

    def record_auth_failure(self, email: str | None, reason: str) -> None:
        self._write_metric("auth/failures", 1.0, {"email": email or "unknown", "reason": reason})

    def _write_metric(self, metric_name: str, value: float, labels: dict[str, str]) -> None:
        if not self.client or not monitoring_v3:
            return

        # Fire and forget asynchronously to prevent blocking request-response cycle
        asyncio.create_task(self._submit_to_gcp_async(metric_name, value, labels))

    async def _submit_to_gcp_async(self, metric_name: str, value: float, labels: dict[str, str]) -> None:
        try:
            await asyncio.to_thread(self._submit_to_gcp_sync, metric_name, value, labels)
        except Exception as e:
            logger.warning(f"Failed to publish metric {metric_name} to Cloud Monitoring: {e}")

    def _submit_to_gcp_sync(self, metric_name: str, value: float, labels: dict[str, str]) -> None:
        project_id = self.settings.google_cloud_project
        if not project_id:
            return

        project_name = f"projects/{project_id}"
        series = monitoring_v3.TimeSeries()
        series.metric.type = f"custom.googleapis.com/civic_memory/{metric_name}"
        series.resource.type = "global"

        # Apply custom labels
        series.metric.labels.update(labels)

        # Build data point
        point = series.points.add()
        point.value.double_value = float(value)
        
        now = time.time()
        seconds = int(now)
        nanos = int((now - seconds) * 10**9)
        point.interval.end_time.seconds = seconds
        point.interval.end_time.nanos = nanos

        # Publish metric to GCP
        self.client.create_time_series(name=project_name, time_series=[series])
