import logging

from fastapi import APIRouter, Depends, HTTPException

from app.schemas import KnowledgeExtractionRequest, KnowledgeExtractionResponse
from app.services.ai_provider import AIProvider
from app.services.provider_registry import get_ai_provider
from app.security import Principal, Role, require_role

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/extract", response_model=KnowledgeExtractionResponse)
def extract_knowledge(
    payload: KnowledgeExtractionRequest,
    provider: AIProvider = Depends(get_ai_provider),
    principal: Principal = Depends(require_role(Role.MEMBER)),
) -> KnowledgeExtractionResponse:
    try:
        knowledge_objects = provider.extract_knowledge(
            ocr_text=payload.ocr_text,
            max_objects_per_type=payload.max_objects_per_type,
        )
        return KnowledgeExtractionResponse(knowledge_objects=knowledge_objects)
    except Exception as exc:  # pragma: no cover
        logger.exception("Knowledge extraction failed")
        raise HTTPException(status_code=500, detail="Knowledge extraction failed") from exc
