from __future__ import annotations

from dataclasses import dataclass

from app.core.settings import AppSettings

try:
    from google.cloud import bigquery
    from google.cloud import documentai
    from google.cloud import pubsub_v1
    from google.cloud import speech
    from google.cloud import storage
    from google.cloud import translate_v2 as translate
    from google.cloud import vision
    from google.cloud import monitoring_v3
except Exception:  # pragma: no cover
    bigquery = None
    documentai = None
    pubsub_v1 = None
    speech = None
    storage = None
    translate = None
    vision = None
    monitoring_v3 = None


@dataclass
class GoogleClients:
    storage_client: object | None
    document_ai_client: object | None
    vision_client: object | None
    speech_client: object | None
    translation_client: object | None
    pubsub_publisher: object | None
    bigquery_client: object | None
    monitoring_client: object | None

    @classmethod
    def from_settings(cls, settings: AppSettings) -> "GoogleClients":
        if not settings.use_google_services:
            return cls(None, None, None, None, None, None, None, None)

        return cls(
            storage_client=storage.Client(project=settings.google_cloud_project) if storage else None,
            document_ai_client=documentai.DocumentProcessorServiceClient() if documentai else None,
            vision_client=vision.ImageAnnotatorClient() if vision else None,
            speech_client=speech.SpeechClient() if speech else None,
            translation_client=translate.Client() if translate else None,
            pubsub_publisher=pubsub_v1.PublisherClient() if pubsub_v1 else None,
            bigquery_client=bigquery.Client(project=settings.google_cloud_project) if bigquery else None,
            monitoring_client=monitoring_v3.MetricServiceClient() if monitoring_v3 else None,
        )
