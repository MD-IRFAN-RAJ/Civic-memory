import time
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import QueryRequest, QueryResponse
from app.services.ai_provider import AIProvider
from app.services.provider_registry import get_ai_provider
from app.services.rag_pipeline import answer_with_evidence
from app.services.analytics import AnalyticsService
from app.dependencies import analytics_service_dependency, monitoring_service_dependency
from app.security import Principal, Role, require_role
from app.services.monitoring import MonitoringService

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def query_memory(
    payload: QueryRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    provider: AIProvider = Depends(get_ai_provider),
    principal: Principal = Depends(require_role(Role.MEMBER)),
    analytics: AnalyticsService = Depends(analytics_service_dependency),
    monitoring: MonitoringService = Depends(monitoring_service_dependency),
):
    try:
        # Measure AI/RAG roundtrip latency
        start_time = time.perf_counter()
        rag_result = answer_with_evidence(db=db, provider=provider, question=payload.question, top_k=payload.top_k)
        latency_ms = (time.perf_counter() - start_time) * 1000
        
        monitoring.record_ai_latency(model_name="query-model", latency_ms=latency_ms)

        # Get organization_id safely from principal claims
        org_id = principal.claims.get("organization_id") if principal.claims else None
        
        # Resolve user_id to integer for database analytics compatibility
        db_user_id = None
        if principal.user_id:
            try:
                db_user_id = int(principal.user_id)
            except ValueError:
                db_user_id = abs(hash(principal.user_id)) % 1000000 + 1
        
        # Log query to analytics
        background_tasks.add_task(
            analytics.ingest_user_query,
            user_id=db_user_id,
            organization_id=org_id,
            query_text=payload.question,
            response_length=len(rag_result.answer)
        )
        
        # Log AI usage with estimated token footprint (1 token ~= 4 chars)
        prompt_tokens = len(payload.question) // 4
        response_tokens = len(rag_result.answer) // 4
        total_tokens = prompt_tokens + response_tokens
        
        background_tasks.add_task(
            analytics.ingest_ai_usage,
            user_id=db_user_id,
            organization_id=org_id,
            model_name="query-model",
            token_usage=total_tokens
        )
        
        # Record AI token usage metric
        monitoring.record_token_usage(model_name="query-model", tokens=total_tokens)
        
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return QueryResponse(
        answer=rag_result.answer,
        why=rag_result.why,
        evidence=rag_result.evidence,
        source=rag_result.source,
        page=rag_result.page,
        related_policies=rag_result.related_policies or [],
        related_decisions=rag_result.related_decisions or [],
        confidence=rag_result.confidence,
        sources=rag_result.citations or [],
    )
