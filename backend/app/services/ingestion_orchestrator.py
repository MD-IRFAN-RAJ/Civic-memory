from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.adapters import AdapterRegistry
from app.ingestion.base import AdapterInput
from app.models import CommunityRecord, KnowledgeObject
from app.schemas import IngestionRequest, IngestionResponse
from app.services.ai_provider import AIProvider
from app.services.audit import log_action
from app.services.knowledge_fusion import KnowledgeFusionEngine
from app.services.multimodal_pipeline import MultimodalPipeline
from app.services.rag_pipeline import store_knowledge_embeddings, store_record_embeddings


class IngestionOrchestrator:
    def __init__(self, provider: AIProvider) -> None:
        self.provider = provider
        self.registry = AdapterRegistry()
        self.pipeline = MultimodalPipeline(provider=provider)
        self.fusion = KnowledgeFusionEngine()

    async def ingest(
        self,
        db: Session,
        payload: IngestionRequest,
        user_id: int | None,
    ) -> IngestionResponse:
        adapter = self.registry.get(payload.source_type)
        adapted = await adapter.adapt(
            AdapterInput(
                source_type=payload.source_type,
                raw_content=payload.raw_content,
                title=payload.title,
                metadata=payload.metadata,
            )
        )

        processed, extracted = await self.pipeline.run(
            source_type=payload.source_type,
            raw_content=adapted.raw_content,
            metadata=adapted.source_metadata,
        )

        record = CommunityRecord(
            organization_id=payload.organization_id,
            uploaded_by_user_id=user_id,
            title=adapted.title,
            original_filename=adapted.source_metadata.get("filename", adapted.title),
            storage_path=f"ingested://{payload.source_type.value}/{adapted.title}",
            storage_url=None,
            extracted_text=processed.normalized_text,
            is_public=payload.is_public,
        )
        db.add(record)
        db.flush()

        embedding_count = store_record_embeddings(db=db, provider=self.provider, community_record=record, text=processed.normalized_text)

        existing = db.scalars(
            select(KnowledgeObject).where(KnowledgeObject.organization_id == payload.organization_id).limit(300)
        ).all()

        knowledge_count = 0
        for item in extracted:
            fusion_result = self.fusion.resolve(db, self.provider, item, existing)
            source_label = f"record:{record.id}"

            if fusion_result.action == "merge" and fusion_result.target is not None:
                self.fusion.merge_into(fusion_result.target, item, source_label=source_label, similarity=fusion_result.similarity, provider=self.provider)
                db.add(fusion_result.target)
                knowledge_row = fusion_result.target
            else:
                knowledge_row = KnowledgeObject(
                    organization_id=payload.organization_id,
                    community_record_id=record.id,
                    object_type=item.object_type.value,
                    title=item.title,
                    summary=item.summary,
                    status=item.status,
                    event_date=item.date,
                    stakeholders=item.stakeholders,
                    confidence=item.confidence,
                    metadata_json=self.fusion.initialize_metadata(item, source_label=source_label),
                    source_snippet=item.source_snippet,
                    is_public=payload.is_public,
                )
                db.add(knowledge_row)
                db.flush()
                existing.append(knowledge_row)

            embedding_count += store_knowledge_embeddings(db=db, provider=self.provider, knowledge_object=knowledge_row)
            knowledge_count += 1

        log_action(
            db=db,
            action="ingestion.completed",
            resource_type="community_record",
            resource_id=str(record.id),
            organization_id=payload.organization_id,
            user_id=user_id,
            details={"source_type": payload.source_type.value, "knowledge_count": knowledge_count},
        )

        db.commit()
        db.refresh(record)

        return IngestionResponse(
            community_record_id=record.id,
            source_type=payload.source_type,
            knowledge_object_count=knowledge_count,
            embedding_chunk_count=embedding_count,
            confidence=adapted.confidence,
            timestamp=adapted.timestamp,
        )
