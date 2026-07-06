from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CommunityRecord, Insight, KnowledgeObject
from app.schemas import DashboardMetricsResponse, RecentInsightItem, RecentUploadItem
from app.security import Role, require_role

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/metrics", response_model=DashboardMetricsResponse)
def get_metrics(
    db: Session = Depends(get_db),
    _principal=Depends(require_role(Role.MEMBER)),
):
    aggregate_stmt = select(
        func.count(func.distinct(CommunityRecord.id)).label("total_community_records"),
        func.count(func.distinct(KnowledgeObject.id)).label("knowledge_objects"),
        func.sum(case((KnowledgeObject.object_type == "Policy", 1), else_=0)).label("policies"),
        func.sum(case((KnowledgeObject.object_type == "Complaint", 1), else_=0)).label("complaints"),
        func.sum(case((KnowledgeObject.object_type == "Event", 1), else_=0)).label("events"),
        func.sum(
            case(
                (
                    (KnowledgeObject.object_type == "Task") & (KnowledgeObject.status.in_(["pending", "open"])),
                    1,
                ),
                else_=0,
            )
        ).label("pending_tasks"),
    ).select_from(CommunityRecord).join(
        KnowledgeObject,
        KnowledgeObject.community_record_id == CommunityRecord.id,
        isouter=True,
    )

    metrics = db.execute(aggregate_stmt).mappings().one()

    recent_upload_rows = db.scalars(
        select(CommunityRecord).order_by(CommunityRecord.created_at.desc()).limit(8)
    ).all()
    recent_insight_rows = db.scalars(
        select(Insight).order_by(Insight.created_at.desc()).limit(8)
    ).all()

    return DashboardMetricsResponse(
        total_community_records=int(metrics["total_community_records"] or 0),
        knowledge_objects=int(metrics["knowledge_objects"] or 0),
        policies=int(metrics["policies"] or 0),
        complaints=int(metrics["complaints"] or 0),
        events=int(metrics["events"] or 0),
        pending_tasks=int(metrics["pending_tasks"] or 0),
        recent_uploads=[
            RecentUploadItem(
                id=row.id,
                title=row.title,
                original_filename=row.original_filename,
                created_at=row.created_at,
            )
            for row in recent_upload_rows
        ],
        recent_insights=[
            RecentInsightItem(
                id=row.id,
                title=row.title,
                summary=row.summary,
                confidence=row.confidence,
                created_at=row.created_at,
            )
            for row in recent_insight_rows
        ],
    )
