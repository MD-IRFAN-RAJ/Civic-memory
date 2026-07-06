from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AppSettings:
    app_env: str
    app_name: str
    auto_create_schema: bool
    google_cloud_project: str
    google_cloud_location: str
    gcs_bucket: str
    storage_provider: str
    ai_provider: str
    vertex_model_name: str
    vertex_embedding_model: str
    document_ai_processor_id: str
    document_ai_location: str
    firebase_project_id: str
    firebase_credentials_path: str
    pubsub_topic_ingestion: str
    bigquery_dataset: str
    use_google_services: bool
    enable_cloud_logging: bool
    enable_cloud_monitoring: bool
    database_pool_size: int
    database_max_overflow: int



def _to_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}



def get_settings() -> AppSettings:
    return AppSettings(
        app_env=os.getenv("APP_ENV", "development"),
        app_name=os.getenv("APP_NAME", "Civic Memory API"),
        auto_create_schema=_to_bool(os.getenv("AUTO_CREATE_SCHEMA"), default=False),
        google_cloud_project=os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("PROJECT_ID") or "",
        google_cloud_location=os.getenv("GOOGLE_CLOUD_LOCATION") or os.getenv("REGION") or "us-central1",
        gcs_bucket=os.getenv("GCS_BUCKET", ""),
        storage_provider=os.getenv("STORAGE_PROVIDER", "local").lower(),
        ai_provider=os.getenv("AI_PROVIDER", "vertex").lower(),
        vertex_model_name=os.getenv("VERTEX_MODEL_NAME", "gemini-1.5-pro"),
        vertex_embedding_model=os.getenv("VERTEX_EMBEDDING_MODEL", "text-embedding-004"),
        document_ai_processor_id=os.getenv("DOCUMENT_AI_PROCESSOR_ID", ""),
        document_ai_location=os.getenv("DOCUMENT_AI_LOCATION", "us"),
        firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", ""),
        firebase_credentials_path=os.getenv("FIREBASE_CREDENTIALS_PATH", ""),
        pubsub_topic_ingestion=os.getenv("PUBSUB_TOPIC_INGESTION", "community-record-ingestion"),
        bigquery_dataset=os.getenv("BIGQUERY_DATASET", "civic_memory_analytics"),
        use_google_services=_to_bool(os.getenv("USE_GOOGLE_SERVICES"), default=False),
        enable_cloud_logging=_to_bool(os.getenv("ENABLE_CLOUD_LOGGING"), default=False),
        enable_cloud_monitoring=_to_bool(os.getenv("ENABLE_CLOUD_MONITORING"), default=False),
        database_pool_size=int(os.getenv("DATABASE_POOL_SIZE", "5")),
        database_max_overflow=int(os.getenv("DATABASE_MAX_OVERFLOW", "10")),
    )
