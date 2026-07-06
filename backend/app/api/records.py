import asyncio
import logging
import hashlib
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db, SessionLocal
from app.dependencies import storage_provider_dependency, input_router_dependency, ai_provider_dependency, analytics_service_dependency, monitoring_service_dependency
from app.models import CommunityRecord, KnowledgeObject, User
from app.security import Principal, Role, require_role
from app.schemas import UploadResponse
from app.services.audit import log_action
from app.services.storage_provider import StorageProvider
from app.services.ingestion.router import InputRouter
from app.services.ai_provider import AIProvider
from app.services.knowledge_fusion import KnowledgeFusionEngine
from app.services.rag_pipeline import store_record_embeddings, store_knowledge_embeddings
from app.services.analytics import AnalyticsService
from app.services.monitoring import MonitoringService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/records", tags=["records"])


def resolve_user_id(db: Session, principal: Principal) -> int | None:
    if not principal.user_id:
        return None
        
    # Check by email first to prevent email unique constraint violations
    if principal.email:
        existing_user = db.query(User).filter(User.email == principal.email).first()
        if existing_user:
            return existing_user.id

    try:
        user_id_int = int(principal.user_id)
    except ValueError:
        # Use MD5 for deterministic integer hashing across server restarts
        h = hashlib.md5(principal.user_id.encode('utf-8')).hexdigest()
        user_id_int = int(h[:7], 16)
        
    # Ensure user exists in database to satisfy foreign keys
    user_exists = db.query(User).filter(User.id == user_id_int).first() is not None
    if not user_exists:
        role_str = principal.role.value if hasattr(principal.role, "value") else str(principal.role)
        mock_user = User(
            id=user_id_int,
            email=principal.email or f"user{user_id_int}@example.com",
            role=role_str
        )
        db.add(mock_user)
        try:
            db.commit()
        except Exception:
            db.rollback()
            if principal.email:
                existing_user = db.query(User).filter(User.email == principal.email).first()
                if existing_user:
                    return existing_user.id
            raise
        
    return user_id_int


async def process_media_pipeline(
    record_id: int, 
    content: bytes, 
    mime_type: str,
    filename: str,
    input_router: InputRouter,
    ai_provider: AIProvider,
    analytics: AnalyticsService,
    monitoring: MonitoringService
):
    try:
        try:
            processed = await input_router.route_and_process(content=content, mime_type=mime_type, filename=filename)
        except Exception as ocr_err:
            monitoring.record_ocr_failure(processor_type=mime_type, reason=str(ocr_err))
            raise ocr_err
        
        knowledge_objects = []
        if processed.extracted_text:
            knowledge_objects = await asyncio.to_thread(
                ai_provider.extract_knowledge, 
                processed.extracted_text
            )
            
        with SessionLocal() as db:
            record = db.query(CommunityRecord).filter(CommunityRecord.id == record_id).first()
            if record:
                record.extracted_text = processed.extracted_text
                record.layout_metadata = processed.layout_metadata
                record.tables = processed.tables
                record.confidence = processed.confidence
                
                # Store record embeddings
                if processed.extracted_text:
                    chunks = store_record_embeddings(
                        db=db,
                        provider=ai_provider,
                        community_record=record,
                        text=processed.extracted_text
                    )
                    
                    monitoring.record_embedding_generation(chunk_count=chunks, dimensions=96)
                    
                    estimated_tokens = len(processed.extracted_text) // 4
                    await analytics.ingest_ai_usage(
                        user_id=record.uploaded_by_user_id,
                        organization_id=record.organization_id,
                        model_name="extraction-model",
                        token_usage=estimated_tokens
                    )
                    
                    monitoring.record_token_usage(model_name="extraction-model", tokens=estimated_tokens)
                
                # Setup Fusion Engine
                fusion = KnowledgeFusionEngine()
                
                # Get existing candidates for organization
                existing = db.scalars(
                    select(KnowledgeObject)
                    .where(KnowledgeObject.organization_id == record.organization_id)
                    .limit(300)
                ).all()
                
                source_label = f"record:{record.id}"
                for ko in knowledge_objects:
                    fusion_result = fusion.resolve(db, ai_provider, ko, existing)
                    
                    if fusion_result.action == "merge" and fusion_result.target is not None:
                        fusion.merge_into(
                            target=fusion_result.target,
                            incoming=ko,
                            source_label=source_label,
                            similarity=fusion_result.similarity,
                            provider=ai_provider
                        )
                        db.add(fusion_result.target)
                        knowledge_row = fusion_result.target
                    else:
                        knowledge_row = KnowledgeObject(
                            organization_id=record.organization_id,
                            community_record_id=record.id,
                            object_type=ko.object_type.value,
                            title=ko.title,
                            summary=ko.summary,
                            status=ko.status,
                            event_date=ko.date,
                            stakeholders=ko.stakeholders,
                            confidence=ko.confidence,
                            metadata_json=fusion.initialize_metadata(ko, source_label=source_label),
                            source_snippet=ko.source_snippet,
                            is_public=record.is_public,
                        )
                        db.add(knowledge_row)
                        db.flush()
                        existing.append(knowledge_row)
                    
                    chunks = store_knowledge_embeddings(db=db, provider=ai_provider, knowledge_object=knowledge_row)
                    monitoring.record_embedding_generation(chunk_count=chunks, dimensions=96)
                    
                    await analytics.ingest_knowledge_object(
                        object_id=knowledge_row.id,
                        organization_id=record.organization_id,
                        record_id=record.id,
                        object_type=knowledge_row.object_type,
                        title=knowledge_row.title,
                        status=knowledge_row.status,
                        confidence=knowledge_row.confidence
                    )
                    
                db.commit()
    except Exception as e:
        logger.error(f"Background processing failed for record {record_id}: {e}")


@router.post("/upload", response_model=UploadResponse)
async def upload_record(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    organization_id: int | None = Form(default=None),
    uploaded_by_user_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_role(Role.MEMBER)),
    storage_provider: StorageProvider = Depends(storage_provider_dependency),
    input_router: InputRouter = Depends(input_router_dependency),
    ai_provider: AIProvider = Depends(ai_provider_dependency),
    analytics: AnalyticsService = Depends(analytics_service_dependency),
    monitoring: MonitoringService = Depends(monitoring_service_dependency),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    content = await file.read()
    try:
        upload_result = await storage_provider.upload_file(
            filename=file.filename,
            content=content,
            content_type=file.content_type
        )
        saved_path = upload_result["path"]
        storage_url = upload_result.get("url")
        
        monitoring.record_storage_operation(op_type="write", bytes_count=len(content))
    except Exception as exc:
        monitoring.record_upload_failure(filename=file.filename, reason=str(exc))
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(exc)}") from exc
    
    # Resolve uploaded_by_user_id
    db_user_id = resolve_user_id(db, principal)
    
    record = CommunityRecord(
        organization_id=organization_id,
        uploaded_by_user_id=uploaded_by_user_id or db_user_id,
        title=file.filename,
        original_filename=file.filename,
        storage_path=str(saved_path),
        storage_url=storage_url,
    )
    try:
        db.add(record)
        db.flush()
        log_action(
            db=db,
            action="record.uploaded",
            resource_type="community_record",
            resource_id=str(record.id),
            organization_id=organization_id,
            user_id=db_user_id,
            details={"filename": file.filename},
        )
        db.commit()
        db.refresh(record)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to persist community record") from exc

    # Ingest upload event asynchronously
    background_tasks.add_task(
        analytics.ingest_upload,
        record_id=record.id,
        organization_id=organization_id,
        user_id=db_user_id,
        title=file.filename,
        filename=file.filename,
        source_type=file.content_type or "application/octet-stream"
    )

    background_tasks.add_task(
        process_media_pipeline,
        record_id=record.id,
        content=content,
        mime_type=file.content_type or "application/octet-stream",
        filename=file.filename,
        input_router=input_router,
        ai_provider=ai_provider,
        analytics=analytics,
        monitoring=monitoring
    )

    return UploadResponse(id=record.id)
