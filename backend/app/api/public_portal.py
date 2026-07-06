from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Embedding, KnowledgeObject
from app.schemas import KnowledgeObject as KnowledgeObjectSchema
from app.schemas import PaginatedKnowledgeObjectResponse, PaginatedTimelineResponse, TimelineItem
from app.security import get_current_principal

router = APIRouter(prefix="/public", tags=["public-portal"])


def _apply_public_search(stmt, search: str | None, db: Session):
    if not search:
        return stmt

    search = search.strip()
    if not search:
        return stmt

    conditions = [
        KnowledgeObject.title.ilike(f"%{search}%"),
        KnowledgeObject.summary.ilike(f"%{search}%"),
        KnowledgeObject.source_snippet.ilike(f"%{search}%"),
    ]

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        conditions.append(
            func.to_tsvector(
                "english",
                func.coalesce(KnowledgeObject.title, "")
                + " "
                + func.coalesce(KnowledgeObject.summary, "")
                + " "
                + func.coalesce(KnowledgeObject.source_snippet, ""),
            ).op("@@")(func.plainto_tsquery("english", search))
        )

    return stmt.where(or_(*conditions))


def _to_schema(row: KnowledgeObject) -> KnowledgeObjectSchema:
    return KnowledgeObjectSchema(
        id=row.id,
        community_record_id=row.community_record_id,
        object_type=row.object_type,
        title=row.title,
        summary=row.summary,
        status=row.status,
        date=row.event_date,
        stakeholders=row.stakeholders,
        confidence=row.confidence,
        metadata=row.metadata_json,
        source_snippet=row.source_snippet,
        is_public=row.is_public,
        created_at=row.created_at,
    )


def _list_public_by_type(
    object_type: str,
    page: int,
    size: int,
    search: str | None,
    db: Session,
) -> PaginatedKnowledgeObjectResponse:
    base_stmt = select(KnowledgeObject).where(
        and_(
            KnowledgeObject.is_public.is_(True),
            KnowledgeObject.object_type == object_type,
        )
    )
    filtered_stmt = _apply_public_search(base_stmt, search, db)
    total = db.scalar(select(func.count()).select_from(filtered_stmt.subquery())) or 0
    rows = db.scalars(
        filtered_stmt.order_by(KnowledgeObject.created_at.desc()).offset((page - 1) * size).limit(size)
    ).all()

    return PaginatedKnowledgeObjectResponse(
        page=page,
        size=size,
        total=int(total),
        items=[_to_schema(row) for row in rows],
    )


@router.get("/decisions", response_model=PaginatedKnowledgeObjectResponse)
def list_public_decisions(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
):
    return _list_public_by_type(object_type="Decision", page=page, size=size, search=search, db=db)


@router.get("/policies", response_model=PaginatedKnowledgeObjectResponse)
def list_public_policies(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
):
    return _list_public_by_type(object_type="Policy", page=page, size=size, search=search, db=db)


@router.get("/timeline", response_model=PaginatedTimelineResponse)
def public_timeline(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=30, ge=1, le=100),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
):
    base_stmt = select(KnowledgeObject).where(KnowledgeObject.is_public.is_(True))
    filtered_stmt = _apply_public_search(base_stmt, search, db)

    total = db.scalar(select(func.count()).select_from(filtered_stmt.subquery())) or 0
    rows = db.scalars(
        filtered_stmt.order_by(KnowledgeObject.event_date.desc().nullslast(), KnowledgeObject.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    ).all()

    return PaginatedTimelineResponse(
        page=page,
        size=size,
        total=int(total),
        items=[
            TimelineItem(
                id=row.id,
                object_type=row.object_type,
                title=row.title,
                summary=row.summary,
                date=row.event_date,
                status=row.status,
                created_at=row.created_at,
            )
            for row in rows
        ],
    )


@router.get("/evidence/{knowledge_object_id}")
def view_evidence(
    knowledge_object_id: int,
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
):
    knowledge_object = db.get(KnowledgeObject, knowledge_object_id)
    if not knowledge_object or not knowledge_object.is_public:
        raise HTTPException(status_code=404, detail="Knowledge object not found")

    evidence = db.scalars(
        select(Embedding)
        .where(
            or_(
                Embedding.knowledge_object_id == knowledge_object_id,
                Embedding.community_record_id == knowledge_object.community_record_id,
            )
        )
        .order_by(Embedding.chunk_index.asc())
        .limit(40)
    ).all()

    return {
        "knowledge_object_id": knowledge_object.id,
        "title": knowledge_object.title,
        "evidence": [
            {
                "embedding_id": item.id,
                "chunk_index": item.chunk_index,
                "chunk_text": item.chunk_text,
                "model_name": item.model_name,
            }
            for item in evidence
        ],
    }
