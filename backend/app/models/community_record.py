from datetime import datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CommunityRecord(Base):
    __tablename__ = "community_records"
    __table_args__ = (
        Index("ix_community_records_org_created", "organization_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True, index=True)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    layout_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tables: Mapped[list | None] = mapped_column(JSON, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    record_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    is_public: Mapped[bool] = mapped_column(default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    organization = relationship("Organization", back_populates="community_records")
    uploaded_by = relationship("User", back_populates="uploaded_records")
    knowledge_objects = relationship("KnowledgeObject", back_populates="community_record", cascade="all, delete-orphan")
    embeddings = relationship("Embedding", back_populates="community_record", cascade="all, delete-orphan")
