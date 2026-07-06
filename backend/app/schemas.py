from __future__ import annotations

import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    id: int
    status: str = Field(default="uploaded")


class ProcessResponse(BaseModel):
    id: int
    status: str = Field(default="processed")
    text: str


class QueryRequest(BaseModel):
    question: str
    top_k: int = Field(default=8, ge=1, le=20)


class Citation(BaseModel):
    embedding_id: int
    community_record_id: int | None = None
    knowledge_object_id: int | None = None
    source_title: str
    snippet: str
    score: float


class QueryResponse(BaseModel):
    answer: str
    why: str | None = None
    evidence: str | None = None
    source: str | None = None
    page: int | None = None
    related_policies: list[str] = Field(default_factory=list)
    related_decisions: list[str] = Field(default_factory=list)
    confidence: float
    sources: list[Citation] = Field(default_factory=list)


class KnowledgeObjectType(str, Enum):
    DECISION = "Decision"
    POLICY = "Policy"
    RULE = "Rule"
    GUIDELINE = "Guideline"
    NOTICE = "Notice"
    COMPLAINT = "Complaint"
    MAINTENANCE = "Maintenance"
    TASK = "Task"
    PROJECT = "Project"
    DONATION = "Donation"
    VENDOR = "Vendor"
    FINANCIAL_RECORD = "Financial Record"
    ANNOUNCEMENT = "Announcement"
    EVENT = "Event"
    MEETING_OUTCOME = "Meeting Outcome"
    MEMBER_REQUEST = "Member Request"


class KnowledgeObject(BaseModel):
    object_type: KnowledgeObjectType
    id: int | None = None
    community_record_id: int | None = None
    title: str
    summary: str
    status: str
    date: datetime.date | None = None
    stakeholders: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_snippet: str
    is_public: bool = True
    created_at: datetime.datetime | None = None

    # New fields for Community Knowledge Engine
    description: str | None = None
    keywords: list[str] = Field(default_factory=list)
    page_number: int | None = None
    source_document: str | None = None
    section_heading: str | None = None
    evidence: str | None = None
    related_objects: list[int] = Field(default_factory=list)


class KnowledgeExtractionRequest(BaseModel):
    ocr_text: str = Field(min_length=1)
    source_id: int | None = None
    max_objects_per_type: int = Field(default=3, ge=1, le=20)


class KnowledgeExtractionResponse(BaseModel):
    knowledge_objects: list[KnowledgeObject]


class RecentUploadItem(BaseModel):
    id: int
    title: str | None = None
    original_filename: str
    created_at: datetime.datetime


class RecentInsightItem(BaseModel):
    id: int
    title: str
    summary: str
    confidence: float
    created_at: datetime.datetime


class DashboardMetricsResponse(BaseModel):
    total_community_records: int
    knowledge_objects: int
    policies: int
    complaints: int
    events: int
    pending_tasks: int
    recent_uploads: list[RecentUploadItem]
    recent_insights: list[RecentInsightItem]


class PaginatedKnowledgeObjectResponse(BaseModel):
    page: int
    size: int
    total: int
    items: list[KnowledgeObject]


class TimelineItem(BaseModel):
    id: int
    object_type: KnowledgeObjectType
    title: str
    summary: str
    date: datetime.date | None = None
    status: str
    created_at: datetime.datetime | None = None


class PaginatedTimelineResponse(BaseModel):
    page: int
    size: int
    total: int
    items: list[TimelineItem]


class InsightResponse(BaseModel):
    id: int
    title: str
    summary: str
    confidence: float
    citations: list[Citation]
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime.datetime


class SourceType(str, Enum):
    PDF = "pdf"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    CSV = "csv"
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    WEBSITE = "website"
    GOOGLE_FORM = "google_form"
    TEXT = "text"


class IngestionRequest(BaseModel):
    source_type: SourceType
    raw_content: str = Field(min_length=1)
    title: str | None = None
    organization_id: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_public: bool = True


class IngestionResponse(BaseModel):
    community_record_id: int
    source_type: SourceType
    knowledge_object_count: int
    embedding_chunk_count: int
    confidence: float
    timestamp: datetime.datetime


class GraphNodeResponse(BaseModel):
    node_id: str
    node_type: str
    attributes: dict[str, Any] = Field(default_factory=dict)
    neighbors: list[str] = Field(default_factory=list)


class GraphPathResponse(BaseModel):
    source_id: str
    target_id: str
    path: list[str] = Field(default_factory=list)


class GraphRelatedResponse(BaseModel):
    node_id: str
    related: list[GraphNodeResponse] = Field(default_factory=list)


class WeeklyInsightReportResponse(BaseModel):
    generated_at: datetime.datetime
    insights: list[InsightResponse]
