from __future__ import annotations

import json
import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.logging import correlation_id_ctx
from app.dependencies import monitoring_service_dependency

logger = logging.getLogger("civic_memory.observability")


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
        request.state.correlation_id = correlation_id

        # Set Correlation ID in contextvars for downstream log records
        token = correlation_id_ctx.set(correlation_id)
        start = time.perf_counter()

        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception:
            status_code = 500
            raise
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            payload = {
                "event": "http_request",
                "correlation_id": correlation_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "latency_ms": duration_ms,
            }
            logger.info(json.dumps(payload))

            # Record API latency in custom metrics
            try:
                monitoring = monitoring_service_dependency()
                monitoring.record_api_latency(
                    method=request.method,
                    path=request.url.path,
                    latency_ms=duration_ms
                )
            except Exception as e:
                logger.warning(f"Failed to record API latency metric: {e}")

            # Reset the contextvar
            correlation_id_ctx.reset(token)
