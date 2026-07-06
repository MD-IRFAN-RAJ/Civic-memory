from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Embedding(Base):
    __tablename__ = "embeddings"
    __table_args__ = (
        Index("ix_embeddings_record_chunk", "community_record_id", "chunk_index"),
        Index("ix_embeddings_object_chunk", "knowledge_object_id", "chunk_index"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True, index=True)
    community_record_id: Mapped[int | None] = mapped_column(ForeignKey("community_records.id"), nullable=True, index=True)
    knowledge_object_id: Mapped[int | None] = mapped_column(ForeignKey("knowledge_objects.id"), nullable=True, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_vector: Mapped[list[float]] = mapped_column(JSON, nullable=False, default=list)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    community_record = relationship("CommunityRecord", back_populates="embeddings")
    knowledge_object = relationship("KnowledgeObject", back_populates="embeddings")
