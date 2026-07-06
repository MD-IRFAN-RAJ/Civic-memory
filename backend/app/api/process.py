from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CommunityRecord, KnowledgeObject
from app.security import Principal, Role, require_role
from app.schemas import ProcessResponse
from app.services.audit import log_action
from app.services.document import extract_text_from_pdf
from app.services.provider_registry import get_ai_provider
from app.services.rag_pipeline import store_knowledge_embeddings, store_record_embeddings
from app.services.storage import save_local_upload
from app.services.ai_provider import AIProvider
from app.api.records import resolve_user_id

router = APIRouter(prefix="/process", tags=["process"])


@router.post("", response_model=ProcessResponse)
def process_pdf(
    file: UploadFile = File(...),
    organization_id: int | None = Form(default=None),
    uploaded_by_user_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_role(Role.MEMBER)),
    provider: AIProvider = Depends(get_ai_provider),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    try:
        _, saved_path = save_local_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    text = extract_text_from_pdf(saved_path)

    # Resolve mock token string user ID to a deterministic integer
    db_user_id = resolve_user_id(db, principal)

    record = CommunityRecord(
        organization_id=organization_id,
        uploaded_by_user_id=uploaded_by_user_id or db_user_id,
        title=file.filename,
        original_filename=file.filename,
        storage_path=str(saved_path),
        storage_url=None,
        extracted_text=text,
    )
    try:
        db.add(record)
        db.flush()
        log_action(
            db=db,
            action="record.processed",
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

    try:
        store_record_embeddings(db=db, provider=provider, community_record=record, text=text)

        knowledge_objects = provider.extract_knowledge(ocr_text=text, max_objects_per_type=3)
        
        # Validation output
        print(f"Knowledge Objects Created: {len(knowledge_objects)}")
        for idx, ko in enumerate(knowledge_objects):
            print(f"{idx + 1} Title: {ko.title} | Page: {ko.page_number} | Evidence: {ko.evidence}")
            
        # Strict validation on generic document titles / headers
        invalid_terms = ["community guidelines", "official circular", "welfare association", "residents welfare", "system requirements", "notice board"]
        failed = False
        for ko in knowledge_objects:
            t_lower = ko.title.lower()
            if any(term in t_lower for term in invalid_terms):
                failed = True
                break
                
        if failed or (len(text) > 100 and len(knowledge_objects) <= 1):
            raise HTTPException(
                status_code=422,
                detail=f"Knowledge extraction failed: Generic document header or title was incorrectly parsed as an object, or count is too low ({len(knowledge_objects)})."
            )

        for item in knowledge_objects:
            db_item = KnowledgeObject(
                organization_id=organization_id,
                community_record_id=record.id,
                object_type=item.object_type.value,
                title=item.title,
                summary=item.summary,
                status=item.status,
                event_date=item.date,
                stakeholders=item.stakeholders,
                confidence=item.confidence,
                metadata_json=item.metadata,
                source_snippet=item.source_snippet,
                is_public=item.is_public,
                description=item.description,
                keywords=item.keywords,
                page_number=item.page_number,
                source_document=file.filename,
                section_heading=item.section_heading,
                evidence=item.evidence,
            )
            db.add(db_item)
            db.flush()
            store_knowledge_embeddings(db=db, provider=provider, knowledge_object=db_item)

        log_action(
            db=db,
            action="knowledge.extracted",
            resource_type="community_record",
            resource_id=str(record.id),
            organization_id=organization_id,
            user_id=db_user_id,
            details={"knowledge_objects": len(knowledge_objects)},
        )

        db.commit()
    except HTTPException as exc:
        db.rollback()
        raise exc
    except Exception as exc:
        db.rollback()
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to extract knowledge: {exc}") from exc

    return ProcessResponse(
        id=record.id,
        text=record.extracted_text,
    )
