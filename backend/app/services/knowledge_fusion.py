from __future__ import annotations

import math
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KnowledgeObject as KnowledgeObjectRow
from app.models import Embedding
from app.schemas import KnowledgeObject
from app.services.ai_provider import AIProvider


class FusionMatch:
    def __init__(self, action: str, target: KnowledgeObjectRow | None, similarity: float) -> None:
        self.action = action
        self.target = target
        self.similarity = similarity


class KnowledgeFusionEngine:
    def __init__(self, merge_threshold: float = 0.85) -> None:
        self.merge_threshold = merge_threshold

    def resolve(
        self,
        db: Session,
        provider: AIProvider,
        incoming: KnowledgeObject,
        candidates: list[KnowledgeObjectRow],
    ) -> FusionMatch:
        if not candidates:
            return FusionMatch(action="create", target=None, similarity=0.0)

        # Generate embedding vector for the incoming knowledge object
        incoming_text = f"{incoming.title} {incoming.summary}"
        try:
            incoming_vector = provider.generate_embeddings([incoming_text])[0]
        except Exception:
            # Fallback to Jaccard-token similarity if embedding generation fails
            best_jaccard: tuple[float, KnowledgeObjectRow | None] = (0.0, None)
            for row in candidates:
                score = self._jaccard_similarity(incoming_text, f"{row.title} {row.summary}")
                if score > best_jaccard[0]:
                    best_jaccard = (score, row)
            
            # Lower Jaccard threshold fallback (Jaccard of 0.5 is high)
            if best_jaccard[1] is not None and best_jaccard[0] >= 0.5:
                return FusionMatch(action="merge", target=best_jaccard[1], similarity=best_jaccard[0])
            return FusionMatch(action="create", target=None, similarity=best_jaccard[0])

        candidate_ids = [c.id for c in candidates if c.id is not None]
        if not candidate_ids:
            return FusionMatch(action="create", target=None, similarity=0.0)

        # Fetch stored embeddings for candidates
        stmt = select(Embedding).where(Embedding.knowledge_object_id.in_(candidate_ids))
        embeddings = db.scalars(stmt).all()

        candidate_vectors: dict[int, list[list[float]]] = {}
        for emb in embeddings:
            if emb.knowledge_object_id is not None:
                candidate_vectors.setdefault(emb.knowledge_object_id, []).append(emb.embedding_vector)

        best: tuple[float, KnowledgeObjectRow | None] = (0.0, None)
        for row in candidates:
            score = 0.0
            if row.id in candidate_vectors and candidate_vectors[row.id]:
                # Calculate maximum cosine similarity across all stored chunks/embeddings of this candidate
                similarities = [
                    self._cosine_similarity(incoming_vector, v)
                    for v in candidate_vectors[row.id]
                ]
                score = max(similarities) if similarities else 0.0
            else:
                # Fallback to Jaccard similarity if candidate has no stored embeddings
                score = self._jaccard_similarity(incoming_text, f"{row.title} {row.summary}")

            if score > best[0]:
                best = (score, row)

        if best[1] is not None and best[0] >= self.merge_threshold:
            return FusionMatch(action="merge", target=best[1], similarity=best[0])
        return FusionMatch(action="create", target=None, similarity=best[0])

    def merge_into(
        self,
        target: KnowledgeObjectRow,
        incoming: KnowledgeObject,
        source_label: str,
        similarity: float,
        provider: AIProvider | None = None,
    ) -> None:
        # Probabilistic confidence combination formula: C_new = 1 - (1 - C_target) * (1 - C_incoming)
        c1 = max(0.0, min(0.99, target.confidence))
        c2 = max(0.0, min(0.99, incoming.confidence))
        combined_confidence = 1.0 - (1.0 - c1) * (1.0 - c2)
        target.confidence = round(min(0.99, combined_confidence), 2)

        # Status conflict resolution
        target.status = self._resolve_conflict_status(target.status, incoming.status)

        # Merge summaries (LLM-based or rule-based fallback)
        if provider is not None:
            try:
                fused = provider.fuse_entities(
                    {
                        "title": target.title,
                        "summary": target.summary,
                        "status": target.status,
                        "confidence": target.confidence,
                    },
                    {
                        "title": incoming.title,
                        "summary": incoming.summary,
                        "status": incoming.status,
                        "confidence": incoming.confidence,
                    },
                )
                target.summary = fused.get("summary", target.summary)
                if "title" in fused and len(fused["title"]) > 3:
                    target.title = fused["title"]
            except Exception:
                target.summary = self._merge_summaries_fallback(target.summary, incoming.summary)
        else:
            target.summary = self._merge_summaries_fallback(target.summary, incoming.summary)

        # Merge stakeholders
        merged_stakeholders = set(target.stakeholders or [])
        merged_stakeholders.update(incoming.stakeholders)
        target.stakeholders = sorted(merged_stakeholders)

        # Merge dates (latest/most specific date)
        if incoming.date:
            if not target.event_date:
                target.event_date = incoming.date
            else:
                # Keep latest date
                target.event_date = max(target.event_date, incoming.date)

        # Track source lineage & history in metadata_json
        metadata = dict(target.metadata_json or {})
        metadata.setdefault("linked_sources", [])
        metadata.setdefault("evidence", [])
        metadata.setdefault("history", [])
        metadata.setdefault("sources", [])
        metadata.setdefault("relationships", [])

        if source_label not in metadata["linked_sources"]:
            metadata["linked_sources"].append(source_label)

        # Extract record ID if possible
        source_record_id = None
        if incoming.community_record_id is not None:
            source_record_id = incoming.community_record_id
        elif "record:" in source_label:
            try:
                source_record_id = int(source_label.split(":")[-1])
            except ValueError:
                pass

        metadata["sources"].append(
            {
                "community_record_id": source_record_id,
                "source_label": source_label,
                "snippet": incoming.source_snippet,
                "confidence": incoming.confidence,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

        metadata["evidence"].append({"snippet": incoming.source_snippet, "confidence": incoming.confidence})

        metadata["history"].append(
            {
                "timestamp": datetime.utcnow().isoformat(),
                "action": "merged",
                "similarity": round(similarity, 4),
                "source": source_label,
            }
        )

        # Merge relationships from incoming object
        target_rels = metadata.get("relationships", [])
        if not isinstance(target_rels, list):
            target_rels = []

        incoming_rels = incoming.metadata.get("relationships", []) if incoming.metadata else []
        if not isinstance(incoming_rels, list):
            incoming_rels = []

        seen_rels = set()
        merged_rels = []
        for r in target_rels + incoming_rels:
            if not isinstance(r, dict):
                continue
            target_obj_id = r.get("target_knowledge_object_id")
            rel_type = r.get("type", "related_to")
            key = (target_obj_id, rel_type)
            if key not in seen_rels:
                seen_rels.add(key)
                merged_rels.append(r)

        metadata["relationships"] = merged_rels
        target.metadata_json = metadata

    def initialize_metadata(self, incoming: KnowledgeObject, source_label: str) -> dict:
        incoming_metadata = incoming.metadata or {}
        
        source_record_id = incoming.community_record_id
        if source_record_id is None and "record:" in source_label:
            try:
                source_record_id = int(source_label.split(":")[-1])
            except ValueError:
                pass

        return {
            **incoming_metadata,
            "linked_sources": [source_label],
            "sources": [
                {
                    "community_record_id": source_record_id,
                    "source_label": source_label,
                    "snippet": incoming.source_snippet,
                    "confidence": incoming.confidence,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            ],
            "evidence": [{"snippet": incoming.source_snippet, "confidence": incoming.confidence}],
            "relationships": incoming_metadata.get("relationships", []),
            "history": [
                {
                    "timestamp": datetime.utcnow().isoformat(),
                    "action": "created",
                    "source": source_label,
                }
            ],
        }

    def _cosine_similarity(self, a: list[float], b: list[float]) -> float:
        if not a or not b:
            return 0.0
        size = min(len(a), len(b))
        if size == 0:
            return 0.0
        dot = sum(a[i] * b[i] for i in range(size))
        mag_a = math.sqrt(sum(a[i] * a[i] for i in range(size)))
        mag_b = math.sqrt(sum(b[i] * b[i] for i in range(size)))
        if mag_a == 0 or mag_b == 0:
            return 0.0
        return dot / (mag_a * mag_b)

    def _jaccard_similarity(self, left: str, right: str) -> float:
        import re
        def token_set(text: str) -> set[str]:
            return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 2}

        left_tokens = token_set(left)
        right_tokens = token_set(right)
        if not left_tokens or not right_tokens:
            return 0.0
        overlap = len(left_tokens.intersection(right_tokens))
        union = len(left_tokens.union(right_tokens))
        return overlap / union if union else 0.0

    def _resolve_conflict_status(self, current: str, incoming: str) -> str:
        precedence = {
            "completed": 6,
            "approved": 5,
            "scheduled": 4,
            "pending": 3,
            "announced": 2,
            "unknown": 1,
            "rejected": 0,
            "cancelled": 0,
        }
        current_weight = precedence.get(current.lower(), 1)
        incoming_weight = precedence.get(incoming.lower(), 1)
        return incoming if incoming_weight >= current_weight else current

    def _merge_summaries_fallback(self, current: str, incoming: str) -> str:
        if incoming.lower() in current.lower():
            return current
        if current.lower() in incoming.lower():
            return incoming
        return f"{current} Also reported: {incoming}"
