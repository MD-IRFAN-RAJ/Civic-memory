from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Index, String, Text, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class KnowledgeObject(Base):
    __tablename__ = "knowledge_objects"
    __table_args__ = (
        Index("ix_knowledge_objects_type_status", "object_type", "status"),
        Index("ix_knowledge_objects_public_date", "is_public", "event_date"),
        Index("ix_knowledge_objects_org_created", "organization_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True, index=True)
    community_record_id: Mapped[int] = mapped_column(ForeignKey("community_records.id"), nullable=False, index=True)
    object_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown")
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    stakeholders: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    source_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    is_public: Mapped[bool] = mapped_column(default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # New columns for Community Knowledge Engine
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    keywords: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_document: Mapped[str | None] = mapped_column(String(512), nullable=True)
    section_heading: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)

    organization = relationship("Organization", back_populates="knowledge_objects")
    community_record = relationship("CommunityRecord", back_populates="knowledge_objects")
    embeddings = relationship("Embedding", back_populates="knowledge_object", cascade="all, delete-orphan")

    relationships_as_source = relationship(
        "KnowledgeRelationship",
        foreign_keys="[KnowledgeRelationship.source_id]",
        back_populates="source_object",
        cascade="all, delete-orphan",
    )
    relationships_as_target = relationship(
        "KnowledgeRelationship",
        foreign_keys="[KnowledgeRelationship.target_id]",
        back_populates="target_object",
        cascade="all, delete-orphan",
    )
