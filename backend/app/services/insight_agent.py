from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import Insight, KnowledgeObject
from app.schemas import Citation, InsightResponse
from app.services.knowledge_graph import KnowledgeGraphService


class CommunityInsightAgent:
    def __init__(self) -> None:
        self.graph_service = KnowledgeGraphService()

    def generate_weekly(self, db: Session, organization_id: int | None = None) -> list[InsightResponse]:
        graph = self.graph_service.build_graph(db=db, organization_id=organization_id, public_only=False)

        insights: list[InsightResponse] = []
        now = datetime.utcnow()

        recurring_complaints = db.scalar(
            select(func.count())
            .select_from(KnowledgeObject)
            .where(KnowledgeObject.object_type == "Complaint")
        ) or 0
        if recurring_complaints >= 2:
            insights.append(
                self._store_insight(
                    db=db,
                    title="Recurring complaints detected",
                    summary=f"Detected {recurring_complaints} complaint records requiring review.",
                    confidence=0.76,
                    citations=self._citation_for_type(db, "Complaint", limit=5),
                    metadata={"signal": "recurring_complaints"},
                    created_at=now,
                )
            )

        pending_tasks = db.scalar(
            select(func.count())
            .select_from(KnowledgeObject)
            .where(and_(KnowledgeObject.object_type == "Task", KnowledgeObject.status.in_(["pending", "open"])))
        ) or 0
        if pending_tasks > 0:
            insights.append(
                self._store_insight(
                    db=db,
                    title="Unfinished projects surfaced",
                    summary=f"There are {pending_tasks} pending tasks with unresolved status.",
                    confidence=0.79,
                    citations=self._citation_for_type(db, "Task", limit=5),
                    metadata={"signal": "pending_tasks"},
                    created_at=now,
                )
            )

        donation_count = db.scalar(
            select(func.count()).select_from(KnowledgeObject).where(KnowledgeObject.object_type == "Donation")
        ) or 0
        if donation_count > 0:
            insights.append(
                self._store_insight(
                    db=db,
                    title="Donation trend activity",
                    summary=f"Donation-related knowledge objects this period: {donation_count}.",
                    confidence=0.71,
                    citations=self._citation_for_type(db, "Donation", limit=5),
                    metadata={"signal": "donation_trend", "graph_nodes": graph.number_of_nodes()},
                    created_at=now,
                )
            )

        db.commit()
        return insights

    def _citation_for_type(self, db: Session, object_type: str, limit: int) -> list[Citation]:
        rows = db.scalars(
            select(KnowledgeObject).where(KnowledgeObject.object_type == object_type).order_by(KnowledgeObject.created_at.desc()).limit(limit)
        ).all()
        return [
            Citation(
                embedding_id=0,
                community_record_id=row.community_record_id,
                knowledge_object_id=row.id,
                source_title=row.title,
                snippet=row.source_snippet[:260],
                score=row.confidence,
            )
            for row in rows
        ]

    def _store_insight(
        self,
        db: Session,
        title: str,
        summary: str,
        confidence: float,
        citations: list[Citation],
        metadata: dict,
        created_at: datetime,
    ) -> InsightResponse:
        row = Insight(
            organization_id=None,
            created_by_user_id=None,
            title=title,
            summary=summary,
            confidence=confidence,
            citations=[item.model_dump() for item in citations],
            metadata_json=metadata,
            created_at=created_at,
        )
        db.add(row)
        db.flush()
        return InsightResponse(
            id=row.id,
            title=row.title,
            summary=row.summary,
            confidence=row.confidence,
            citations=citations,
            metadata=row.metadata_json,
            created_at=row.created_at,
        )
