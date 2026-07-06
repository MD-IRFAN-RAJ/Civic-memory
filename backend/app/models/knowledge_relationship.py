from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

class KnowledgeRelationship(Base):
    __tablename__ = "knowledge_relationships"
    __table_args__ = (
        Index("ix_knowledge_relationships_src_tgt", "source_id", "target_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("knowledge_objects.id", ondelete="CASCADE"), nullable=False)
    target_id: Mapped[int] = mapped_column(ForeignKey("knowledge_objects.id", ondelete="CASCADE"), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False, default="related")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    source_object = relationship(
        "KnowledgeObject",
        foreign_keys=[source_id],
        back_populates="relationships_as_source",
    )
    target_object = relationship(
        "KnowledgeObject",
        foreign_keys=[target_id],
        back_populates="relationships_as_target",
    )
