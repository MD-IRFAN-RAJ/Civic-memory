from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass
import hashlib
import math
import re

from app.schemas import Citation, KnowledgeObject
from app.services.knowledge_extraction import extract_knowledge_objects


@dataclass
class RetrievedChunk:
    embedding_id: int
    text: str
    score: float
    community_record_id: int | None
    knowledge_object_id: int | None
    source_title: str
    page: int | None = None
    section: str | None = None
    heading: str | None = None


@dataclass
class QueryAnswer:
    answer: str
    confidence: float
    citations: list[Citation]
    why: str | None = None
    evidence: str | None = None
    source: str | None = None
    page: int | None = None
    related_policies: list[str] = None
    related_decisions: list[str] = None


class AIProvider(ABC):
    @abstractmethod
    def extract_knowledge(self, ocr_text: str, max_objects_per_type: int = 3) -> list[KnowledgeObject]:
        raise NotImplementedError

    @abstractmethod
    def generate_embeddings(self, chunks: list[str]) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    def answer_query(self, question: str, retrieved_chunks: list[RetrievedChunk]) -> QueryAnswer:
        raise NotImplementedError

    @abstractmethod
    def generate_insights(self, context: str, citations: list[Citation]) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def summarize_document(self, text: str) -> dict:
        raise NotImplementedError

    @abstractmethod
    def fuse_entities(self, entity_a: dict, entity_b: dict) -> dict:
        raise NotImplementedError

    @abstractmethod
    def filter_relevance(self, question: str, retrieved_chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
        raise NotImplementedError

class LocalAIProvider(AIProvider):
    """Local fallback mock implementation of AIProvider with deterministic behavior."""

    def extract_knowledge(self, ocr_text: str, max_objects_per_type: int = 3) -> list[KnowledgeObject]:
        return extract_knowledge_objects(ocr_text=ocr_text, max_objects_per_type=max_objects_per_type)

    def generate_embeddings(self, chunks: list[str]) -> list[list[float]]:
        return [self._hash_embedding(chunk) for chunk in chunks]

    def filter_relevance(self, question: str, retrieved_chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
        # Filter offline based on word match
        stop_words = {"is", "are", "the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "with", "of", "what", "how", "can", "it", "this", "that", "do", "does", "did", "have", "has", "had", "been", "was", "were", "be"}
        q_words = [w for w in re.findall(r"\w+", question.lower()) if w not in stop_words]
        if not q_words:
            return retrieved_chunks
        
        relevant = []
        for chunk in retrieved_chunks:
            if any(w in chunk.text.lower() for w in q_words):
                relevant.append(chunk)
        return relevant if relevant else retrieved_chunks

    def answer_query(self, question: str, retrieved_chunks: list[RetrievedChunk]) -> QueryAnswer:
        if not retrieved_chunks:
            return QueryAnswer(
                answer="I couldn't find information about this in the uploaded community records.",
                confidence=0.0,
                citations=[]
            )

        # Basic local stop words
        stop_words = {"is", "are", "the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "with", "of", "what", "how", "can", "it", "this", "that", "do", "does", "did", "have", "has", "had", "been", "was", "were", "be"}
        q_words = [w for w in re.findall(r"\w+", question.lower()) if w not in stop_words]
        
        has_match = False
        if q_words:
            for chunk in retrieved_chunks:
                if any(w in chunk.text.lower() for w in q_words):
                    has_match = True
                    break
        else:
            has_match = True

        if not has_match:
            return QueryAnswer(
                answer="I couldn't find information about this in the uploaded community records.",
                confidence=0.0,
                citations=[]
            )

        top_chunks = sorted(retrieved_chunks, key=lambda item: item.score, reverse=True)[:3]
        best = top_chunks[0]
        
        # Build a concise, natural-language answer citing the heading/section
        section_info = best.section or "General"
        page_info = f", Page {best.page}" if best.page else ""
        answer = f"Based on retrieved records under {section_info}{page_info}: {self._truncate(best.text, 260)}"

        citations = [
            Citation(
                embedding_id=item.embedding_id,
                community_record_id=item.community_record_id,
                knowledge_object_id=item.knowledge_object_id,
                source_title=item.source_title,
                snippet=self._truncate(item.text, 260),
                score=round(item.score, 4),
            )
            for item in top_chunks
        ]

        confidence = max(0.25, min(0.97, best.score))
        return QueryAnswer(
            answer=answer,
            confidence=round(confidence, 3),
            citations=citations,
            why="Mocked RAG response based on local similarity scoring.",
            evidence=best.text,
            source=best.source_title,
            page=best.page,
            related_policies=[best.heading or "General Policy"],
            related_decisions=[]
        )

    def generate_insights(self, context: str, citations: list[Citation]) -> list[dict]:
        if not context.strip() or not citations:
            return []

        sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", context) if part.strip()]
        top_sentence = sentences[0] if sentences else context[:220]

        return [
            {
                "title": "Evidence-backed summary",
                "summary": self._truncate(top_sentence, 320),
                "confidence": 0.72,
                "citations": [citation.model_dump() for citation in citations[:5]],
                "metadata": {
                    "provider": "local",
                    "citation_count": len(citations),
                },
            }
        ]

    def summarize_document(self, text: str) -> dict:
        return {
            "summary": text[:400],
            "metadata": {
                "provider": "local",
                "prompt": "Create a concise factual summary.",
            },
        }

    def fuse_entities(self, entity_a: dict, entity_b: dict) -> dict:
        merged = {**entity_a, **entity_b}
        merged["summary"] = f"Merged: {entity_a.get('summary', '')} | {entity_b.get('summary', '')}"
        merged["confidence"] = max(entity_a.get("confidence", 0.0), entity_b.get("confidence", 0.0))
        # Keep tracking of both source IDs
        merged["source_ids"] = list(set(entity_a.get("source_ids", []) + entity_b.get("source_ids", [])))
        # Create a relationship
        merged["relationships"] = entity_a.get("relationships", []) + [{"target_id": entity_b.get("id", ""), "type": "MERGED_FROM"}]
        return merged

    def _hash_embedding(self, text: str, dimensions: int = 96) -> list[float]:
        tokens = re.findall(r"[A-Za-z0-9]+", text.lower())
        if not tokens:
            return [0.0] * dimensions

        bag = Counter(tokens)
        vector = [0.0] * dimensions

        for token, freq in bag.items():
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            bucket = int(token_hash[:8], 16) % dimensions
            vector[bucket] += float(freq)

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [round(value / norm, 6) for value in vector]

    def _truncate(self, text: str, max_len: int) -> str:
        compact = re.sub(r"\s+", " ", text).strip()
        if len(compact) <= max_len:
            return compact
        return compact[: max_len - 3].rstrip() + "..."
