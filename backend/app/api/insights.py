from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Insight
from app.schemas import InsightResponse, QueryRequest
from app.security import Principal, Role, require_role
from app.services.audit import log_action
from app.services.ai_provider import AIProvider
from app.services.insight_agent import CommunityInsightAgent
from app.services.provider_registry import get_ai_provider
from app.services.rag_pipeline import answer_with_evidence
from app.api.records import resolve_user_id

router = APIRouter(prefix="/insights", tags=["insights"])


@router.post("/generate", response_model=InsightResponse)
def generate_insight(
    payload: QueryRequest,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_role(Role.MEMBER)),
    provider: AIProvider = Depends(get_ai_provider),
):
    try:
        rag_result = answer_with_evidence(db=db, provider=provider, question=payload.question, top_k=payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    insights = provider.generate_insights(
        context="\n\n".join(citation.snippet for citation in rag_result.citations),
        citations=rag_result.citations,
    )
    if not insights:
        raise HTTPException(status_code=422, detail="No insight generated from evidence")

    # Resolve mock token string user ID to a deterministic integer
    db_user_id = resolve_user_id(db, principal)

    first = insights[0]
    row = Insight(
        organization_id=None,
        created_by_user_id=db_user_id,
        title=first["title"],
        summary=first["summary"],
        confidence=float(first["confidence"]),
        citations=first["citations"],
        metadata_json=first.get("metadata", {}),
    )
    db.add(row)
    db.flush()
    log_action(
        db=db,
        action="insight.generated",
        resource_type="insight",
        resource_id=str(row.id),
        organization_id=row.organization_id,
        user_id=db_user_id,
        details={"question": payload.question},
    )
    db.commit()
    db.refresh(row)

    return InsightResponse(
        id=row.id,
        title=row.title,
        summary=row.summary,
        confidence=row.confidence,
        citations=rag_result.citations,
        metadata=row.metadata_json,
        created_at=row.created_at,
    )


@router.get("/recent", response_model=list[InsightResponse])
def list_recent_insights(
    db: Session = Depends(get_db),
    _principal=Depends(require_role(Role.MEMBER)),
):
    rows = db.scalars(select(Insight).order_by(Insight.created_at.desc()).limit(20)).all()
    return [
        InsightResponse(
            id=row.id,
            title=row.title,
            summary=row.summary,
            confidence=row.confidence,
            citations=row.citations,
            metadata=row.metadata_json,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.post("/weekly-report", response_model=list[InsightResponse])
def generate_weekly_report(
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_role(Role.MEMBER)),
):
    agent = CommunityInsightAgent()
    report = agent.generate_weekly(db=db, organization_id=None)
    
    # Resolve mock token string user ID to a deterministic integer
    db_user_id = resolve_user_id(db, principal)
    
    log_action(
        db=db,
        action="insight.weekly_report.generated",
        resource_type="insight_report",
        resource_id=None,
        organization_id=None,
        user_id=db_user_id,
        details={"insight_count": len(report)},
    )
    db.commit()
    return report
