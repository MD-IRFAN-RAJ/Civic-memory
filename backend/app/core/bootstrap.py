from __future__ import annotations

import logging

from app.core.settings import get_settings
from app.services.google.clients import GoogleClients

logger = logging.getLogger(__name__)


_clients: GoogleClients | None = None


def initialize_google_clients() -> GoogleClients:
    global _clients
    if _clients is not None:
        return _clients

    settings = get_settings()
    _clients = GoogleClients.from_settings(settings)

    if settings.use_google_services:
        # Initialize Vertex AI
        try:
            from google.cloud import aiplatform
            aiplatform.init(
                project=settings.google_cloud_project,
                location=settings.google_cloud_location,
            )
            logger.info("vertex_ai_initialized")
        except Exception as exc:
            logger.warning(f"Failed to initialize Vertex AI SDK: {exc}")

        # Initialize Cloud Logging if enabled
        if settings.enable_cloud_logging:
            try:
                import google.cloud.logging
                logging_client = google.cloud.logging.Client(project=settings.google_cloud_project)
                logging_client.setup_logging()
                logger.info("cloud_logging_initialized")
            except Exception as exc:
                logger.warning(f"Failed to setup Cloud Logging: {exc}")

    logger.info("google_clients_initialized")
    return _clients


def get_google_clients() -> GoogleClients:
    return initialize_google_clients()
