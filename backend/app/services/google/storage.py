from __future__ import annotations

from datetime import timedelta
import io

from app.core.settings import AppSettings
from app.services.storage_provider import StorageProvider


class GoogleCloudStorageProvider(StorageProvider):
    def __init__(self, settings: AppSettings, storage_client: object | None) -> None:
        self.settings = settings
        self.storage_client = storage_client

    async def upload_file(self, *, filename: str, content: bytes, content_type: str | None = None) -> dict:
        if not self.storage_client or not self.settings.gcs_bucket:
            raise RuntimeError("Google Cloud Storage client is not configured")

        bucket = self.storage_client.bucket(self.settings.gcs_bucket)
        blob = bucket.blob(filename)
        blob.upload_from_file(io.BytesIO(content), content_type=content_type)
        return {
            "path": f"gs://{self.settings.gcs_bucket}/{filename}",
            "url": f"https://storage.googleapis.com/{self.settings.gcs_bucket}/{filename}",
            "metadata": {"provider": "gcs", "bucket": self.settings.gcs_bucket},
        }

    async def download_file(self, *, path: str) -> bytes:
        if not self.storage_client:
            raise RuntimeError("Google Cloud Storage client is not configured")

        bucket_name, blob_name = self._parse_path(path)
        bucket = self.storage_client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        return blob.download_as_bytes()

    async def delete_file(self, *, path: str) -> None:
        if not self.storage_client:
            raise RuntimeError("Google Cloud Storage client is not configured")

        bucket_name, blob_name = self._parse_path(path)
        bucket = self.storage_client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.delete()

    async def generate_signed_url(self, *, path: str, expires_in_seconds: int = 900) -> str:
        if not self.storage_client:
            raise RuntimeError("Google Cloud Storage client is not configured")

        bucket_name, blob_name = self._parse_path(path)
        bucket = self.storage_client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        return blob.generate_signed_url(version="v4", expiration=timedelta(seconds=expires_in_seconds), method="GET")

    def _parse_path(self, path: str) -> tuple[str, str]:
        if not path.startswith("gs://"):
            raise ValueError("Invalid GCS path")
        remainder = path[5:]
        bucket, blob = remainder.split("/", 1)
        return bucket, blob
