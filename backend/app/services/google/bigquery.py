from __future__ import annotations

import asyncio
from app.core.settings import AppSettings
from app.services.analytics import AnalyticsService


class BigQueryAnalyticsService(AnalyticsService):
    """Production BigQuery analytics implementation with async thread pool offloading."""

    def __init__(self, settings: AppSettings, client: object | None) -> None:
        self.settings = settings
        self.client = client

    async def ingest_event(self, table_name: str, row: dict) -> None:
        if not self.client:
            return
        table_ref = f"{self.settings.google_cloud_project}.{self.settings.bigquery_dataset}.{table_name}"
        # Run blocking network call in a separate thread
        await asyncio.to_thread(self._insert_rows_sync, table_ref, row)

    def _insert_rows_sync(self, table_ref: str, row: dict) -> None:
        if hasattr(self.client, "insert_rows_json"):
            errors = self.client.insert_rows_json(table_ref, [row])
            if errors:
                raise RuntimeError(f"BigQuery ingestion errors: {errors}")

    async def query(self, sql: str) -> list[dict]:
        if not self.client:
            return []
        return await asyncio.to_thread(self._query_sync, sql)

    def _query_sync(self, sql: str) -> list[dict]:
        if hasattr(self.client, "query"):
            query_job = self.client.query(sql)
            result = query_job.result()
            return [dict(row.items()) for row in result]
        return []

    def community_growth_sql(self) -> str:
        # Optimized full join of daily uploads and member signups
        return f"""
        WITH daily_uploads AS (
            SELECT DATE(created_at) AS day, COUNT(*) AS upload_count
            FROM `{self.settings.google_cloud_project}.{self.settings.bigquery_dataset}.uploads`
            GROUP BY day
        ),
        daily_members AS (
            SELECT DATE(created_at) AS day, COUNT(*) AS member_count
            FROM `{self.settings.google_cloud_project}.{self.settings.bigquery_dataset}.community_growth`
            GROUP BY day
        )
        SELECT 
            COALESCE(u.day, m.day) AS day,
            COALESCE(u.upload_count, 0) AS upload_count,
            COALESCE(m.member_count, 0) AS member_count
        FROM daily_uploads u
        FULL OUTER JOIN daily_members m ON u.day = m.day
        ORDER BY day DESC
        LIMIT 30
        """

    def decisions_sql(self) -> str:
        # Aggregate totals and average confidence grouped by type
        return f"""
        SELECT 
            object_type, 
            COUNT(*) AS total,
            ROUND(AVG(confidence), 2) AS average_confidence
        FROM `{self.settings.google_cloud_project}.{self.settings.bigquery_dataset}.knowledge_objects`
        WHERE object_type IN ('Decision', 'Policy', 'Complaint', 'Donation')
        GROUP BY object_type
        """

    def usage_sql(self) -> str:
        # Capture query counts, AI usage calls, and total token footprint
        return f"""
        SELECT 
            DATE(timestamp) AS day,
            COUNTIF(event_type = 'query') AS user_queries,
            COUNTIF(event_type = 'ai_usage') AS ai_usage,
            SUM(COALESCE(token_usage, 0)) AS tokens
        FROM `{self.settings.google_cloud_project}.{self.settings.bigquery_dataset}.usage_events`
        GROUP BY day
        ORDER BY day DESC
        LIMIT 30
        """
