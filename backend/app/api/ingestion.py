from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import IngestionRequest, IngestionResponse
from app.security import Principal, Role, require_role
from app.services.ai_provider import AIProvider
from app.services.ingestion_orchestrator import IngestionOrchestrator
from app.services.provider_registry import get_ai_provider

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


@router.post("/record", response_model=IngestionResponse)
async def ingest_record(
    payload: IngestionRequest,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_role(Role.MEMBER)),
    provider: AIProvider = Depends(get_ai_provider),
):
    orchestrator = IngestionOrchestrator(provider=provider)
    return await orchestrator.ingest(db=db, payload=payload, user_id=principal.user_id)
