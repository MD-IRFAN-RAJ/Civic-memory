from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
import logging
import os
import re
import sqlite3

logger = logging.getLogger(__name__)


class AnalyticsService(ABC):
    """Abstract Base Class for Analytics operations."""

    @abstractmethod
    async def ingest_event(self, table_name: str, row: dict) -> None:
        """Low-level ingestion of a dictionary event into a table."""
        raise NotImplementedError

    @abstractmethod
    async def query(self, sql: str) -> list[dict]:
        """Execute a SELECT query against the analytics database."""
        raise NotImplementedError

    @abstractmethod
    def community_growth_sql(self) -> str:
        """Returns the optimized SQL query for community growth analysis."""
        raise NotImplementedError

    @abstractmethod
    def decisions_sql(self) -> str:
        """Returns the optimized SQL query for decisions/complaints analysis."""
        raise NotImplementedError

    @abstractmethod
    def usage_sql(self) -> str:
        """Returns the optimized SQL query for user queries and AI usage analysis."""
        raise NotImplementedError

    # Specialized helper methods for async ingestion:
    async def ingest_upload(
        self,
        record_id: int,
        organization_id: int | None,
        user_id: int | None,
        title: str,
        filename: str,
        source_type: str,
    ) -> None:
        row = {
            "record_id": record_id,
            "organization_id": organization_id,
            "uploaded_by_user_id": user_id,
            "title": title,
            "filename": filename,
            "source_type": source_type,
        }
        await self.ingest_event("uploads", row)

    async def ingest_knowledge_object(
        self,
        object_id: int,
        organization_id: int | None,
        record_id: int,
        object_type: str,
        title: str,
        status: str,
        confidence: float,
    ) -> None:
        row = {
            "id": object_id,
            "organization_id": organization_id,
            "community_record_id": record_id,
            "object_type": object_type,
            "title": title,
            "status": status,
            "confidence": confidence,
        }
        await self.ingest_event("knowledge_objects", row)

    async def ingest_user_query(
        self,
        user_id: int | None,
        organization_id: int | None,
        query_text: str,
        response_length: int,
    ) -> None:
        row = {
            "event_type": "query",
            "token_usage": 0,
            "query_text": query_text,
            "response_length": response_length,
            "user_id": user_id,
            "organization_id": organization_id,
            "model_name": None,
        }
        await self.ingest_event("usage_events", row)

    async def ingest_ai_usage(
        self,
        user_id: int | None,
        organization_id: int | None,
        model_name: str,
        token_usage: int,
    ) -> None:
        row = {
            "event_type": "ai_usage",
            "token_usage": token_usage,
            "query_text": None,
            "response_length": 0,
            "user_id": user_id,
            "organization_id": organization_id,
            "model_name": model_name,
        }
        await self.ingest_event("usage_events", row)

    async def ingest_user_registration(
        self,
        user_id: int,
        organization_id: int | None,
        role: str,
    ) -> None:
        row = {
            "user_id": user_id,
            "organization_id": organization_id,
            "role": role,
        }
        await self.ingest_event("community_growth", row)


class LocalAnalyticsService(AnalyticsService):
    """Local analytics implementation storing data in a separate SQLite database file."""

    def __init__(self, db_path: str = "./civic_memory_analytics.db") -> None:
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            # Create isolated analytical tables
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS uploads (
                    record_id INTEGER PRIMARY KEY,
                    organization_id INTEGER,
                    uploaded_by_user_id INTEGER,
                    title TEXT,
                    filename TEXT,
                    source_type TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS knowledge_objects (
                    id INTEGER PRIMARY KEY,
                    organization_id INTEGER,
                    community_record_id INTEGER,
                    object_type TEXT,
                    title TEXT,
                    status TEXT,
                    confidence REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS usage_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    event_type TEXT,
                    token_usage INTEGER,
                    query_text TEXT,
                    response_length INTEGER,
                    user_id INTEGER,
                    organization_id INTEGER,
                    model_name TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS community_growth (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    organization_id INTEGER,
                    role TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    async def ingest_event(self, table_name: str, row: dict) -> None:
        await asyncio.to_thread(self._ingest_event_sync, table_name, row)

    def _ingest_event_sync(self, table_name: str, row: dict) -> None:
        keys = list(row.keys())
        values = [row[k] for k in keys]
        placeholders = ", ".join(["?"] * len(keys))
        columns = ", ".join(keys)

        query = f"INSERT OR REPLACE INTO {table_name} ({columns}) VALUES ({placeholders})"
        try:
            with self._get_connection() as conn:
                conn.execute(query, values)
                conn.commit()
            logger.info(f"[LocalAnalyticsService] Ingested event to {table_name}: {row}")
        except Exception as e:
            logger.error(f"[LocalAnalyticsService] Ingestion failed for {table_name}: {e}")

    async def query(self, sql: str) -> list[dict]:
        return await asyncio.to_thread(self._query_sync, sql)

    def _query_sync(self, sql: str) -> list[dict]:
        # Preprocess BigQuery SQL to make it SQLite compatible by stripping dataset/project prefix
        clean_sql = re.sub(r"`[\w-]+\.[\w-]+\.(\w+)`", r"\1", sql)
        # Handle simple quotes or lack thereof
        clean_sql = re.sub(r"`(\w+)`", r"\1", clean_sql)
        # SQLite compatibility helper for COUNTIF (replace COUNTIF(cond) with SUM(case when cond then 1 else 0 end))
        clean_sql = re.sub(
            r"COUNTIF\(([^)]+)\)", r"SUM(CASE WHEN \1 THEN 1 ELSE 0 END)", clean_sql, flags=re.IGNORECASE
        )

        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(clean_sql)
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"[LocalAnalyticsService] Query failed: {clean_sql} -> {e}")
            return []

    def community_growth_sql(self) -> str:
        # SQLite community growth SQL (using uploads and community growth tables)
        return """
        WITH daily_uploads AS (
            SELECT DATE(created_at) AS day, COUNT(*) AS upload_count
            FROM uploads
            GROUP BY day
        ),
        daily_members AS (
            SELECT DATE(created_at) AS day, COUNT(*) AS member_count
            FROM community_growth
            GROUP BY day
        )
        SELECT 
            COALESCE(u.day, m.day) AS day,
            COALESCE(u.upload_count, 0) AS upload_count,
            COALESCE(m.member_count, 0) AS member_count
        FROM daily_uploads u
        LEFT JOIN daily_members m ON u.day = m.day
        UNION
        SELECT 
            COALESCE(u.day, m.day) AS day,
            COALESCE(u.upload_count, 0) AS upload_count,
            COALESCE(m.member_count, 0) AS member_count
        FROM daily_members m
        LEFT JOIN daily_uploads u ON u.day = m.day
        ORDER BY day DESC
        LIMIT 30
        """

    def decisions_sql(self) -> str:
        return """
        SELECT 
            object_type, 
            COUNT(*) AS total,
            ROUND(AVG(confidence), 2) AS average_confidence
        FROM knowledge_objects
        WHERE object_type IN ('Decision', 'Policy', 'Complaint', 'Donation')
        GROUP BY object_type
        """

    def usage_sql(self) -> str:
        return """
        SELECT 
            DATE(timestamp) AS day,
            SUM(CASE WHEN event_type = 'query' THEN 1 ELSE 0 END) AS user_queries,
            SUM(CASE WHEN event_type = 'ai_usage' THEN 1 ELSE 0 END) AS ai_usage,
            SUM(COALESCE(token_usage, 0)) AS tokens
        FROM usage_events
        GROUP BY day
        ORDER BY day DESC
        LIMIT 30
        """
