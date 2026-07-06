import math
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CommunityRecord, Embedding, KnowledgeObject
from app.schemas import Citation
from app.services.ai_provider import AIProvider, QueryAnswer, RetrievedChunk
from app.services.knowledge_graph import KnowledgeGraphService

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
DEFAULT_TOP_K = 3


@dataclass
class RAGResult:
    answer: str
    confidence: float
    citations: list[Citation]
    why: str | None = None
    evidence: str | None = None
    source: str | None = None
    page: int | None = None
    related_policies: list[str] = None
    related_decisions: list[str] = None


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    text_len = len(normalized)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= text_len:
            break
        start = max(0, end - overlap)

    return chunks


def store_record_embeddings(
    db: Session,
    provider: AIProvider,
    community_record: CommunityRecord,
    text: str,
) -> int:
    # No-op: Do not store raw OCR chunks
    return 0


def store_knowledge_embeddings(db: Session, provider: AIProvider, knowledge_object: KnowledgeObject) -> int:
    # Compile a structured semantic representation of the Knowledge Object to embed
    keywords_list = knowledge_object.keywords or []
    question_examples = (knowledge_object.metadata_json or {}).get("question_examples") or []
    
    embedding_text = (
        f"Title: {knowledge_object.title}\n"
        f"Section: {knowledge_object.section_heading or 'General'}\n"
        f"Evidence: {knowledge_object.evidence or ''}\n"
        f"Keywords: {', '.join(keywords_list)}\n"
        f"Page: {knowledge_object.page_number or 1}\n"
        f"Source: {knowledge_object.source_document or 'Unknown'}\n"
        f"Question Examples: {', '.join(question_examples)}"
    )
    
    vectors = provider.generate_embeddings([embedding_text])
    if not vectors:
        return 0
        
    vector = vectors[0]
    db.add(
        Embedding(
            organization_id=knowledge_object.organization_id,
            community_record_id=knowledge_object.community_record_id,
            knowledge_object_id=knowledge_object.id,
            chunk_index=0,
            chunk_text=embedding_text,
            embedding_vector=vector,
            model_name="vertex-compatible",
            dimensions=len(vector),
        )
    )
    return 1


def _cosine_similarity(a: list[float], b: list[float]) -> float:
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


def retrieve_evidence(db: Session, provider: AIProvider, question: str, top_k: int = DEFAULT_TOP_K) -> list[RetrievedChunk]:
    # 1. Generate query embedding vector
    question_vector = provider.generate_embeddings([question])[0]
    
    # 2. Fetch all embeddings linked to a KnowledgeObject
    embeddings = db.scalars(
        select(Embedding)
        .where(Embedding.knowledge_object_id.is_not(None))
    ).all()

    # Define stop words for keyword match
    stop_words = {"is", "are", "the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "with", "of", "what", "how", "can", "it", "this", "that", "do", "does", "did", "have", "has", "had", "been", "was", "were", "be"}
    q_words = [w for w in re.findall(r"\w+", question.lower()) if w not in stop_words]

    # 3. Score all embeddings using Hybrid Retrieval (Vector + Keyword + Match Boosts + Importance Weight)
    candidates: list[tuple[float, Embedding]] = []
    for embedding in embeddings:
        ko = embedding.knowledge_object
        if not ko:
            continue
            
        vector_score = _cosine_similarity(question_vector, embedding.embedding_vector)
        
        # Keyword score matching title, keywords, section_heading, evidence, and question_examples
        kw_matches = 0
        title_lower = (ko.title or "").lower()
        evidence_lower = (ko.evidence or "").lower()
        section_lower = (ko.section_heading or "").lower()
        ko_keywords = [k.lower() for k in (ko.keywords or [])]
        question_examples = [q.lower() for q in (ko.metadata_json or {}).get("question_examples") or []]
        
        # Check exact/partial title matches
        title_match_bonus = 0.0
        cleaned_question = question.lower().strip(" ?.")
        if title_lower in cleaned_question or cleaned_question in title_lower:
            # Exact or close title match gets a massive boost
            title_match_bonus = 1.5

        for w in q_words:
            if w in title_lower:
                kw_matches += 3.0
            if w in ko_keywords:
                kw_matches += 3.0
            if w in section_lower:
                kw_matches += 2.0
            if w in evidence_lower:
                kw_matches += 1.0
            for q_ex in question_examples:
                if w in q_ex:
                    kw_matches += 2.5
                    break

        max_possible = len(q_words) * 3 if q_words else 1
        keyword_score = min(1.0, kw_matches / max_possible) if q_words else 0.0
        
        # Importance weighting
        importance = (ko.metadata_json or {}).get("importance") or "Medium"
        if isinstance(importance, str):
            importance = importance.lower()
        else:
            importance = "medium"
            
        if importance == "high":
            importance_weight = 1.2
        elif importance == "low":
            importance_weight = 0.8
        else:
            importance_weight = 1.0
            
        # Combine (0.6 Vector + 0.4 Keyword) * Importance + Title Match Bonus
        hybrid_score = ((0.6 * vector_score + 0.4 * keyword_score) * importance_weight) + title_match_bonus
        if hybrid_score > 0:
            candidates.append((hybrid_score, embedding))

    # Sort candidates by combined score and select Top 15 (Context Compression input)
    candidates.sort(key=lambda item: item[0], reverse=True)
    top_15_candidates = candidates[:15]

    if not top_15_candidates:
        return []

    # Map to RetrievedChunks for Gemini filter
    record_ids = {item.community_record_id for _, item in top_15_candidates if item.community_record_id is not None}
    records = db.scalars(select(CommunityRecord).where(CommunityRecord.id.in_(record_ids))).all() if record_ids else []
    record_by_id = {record.id: record for record in records}

    retrieved_top_15: list[RetrievedChunk] = []
    for score, embedding in top_15_candidates:
        ko = embedding.knowledge_object
        record = record_by_id.get(embedding.community_record_id) if embedding.community_record_id else None
        source_title = record.title or record.original_filename if record else "Knowledge source"
        
        # Pass ORIGINAL EVIDENCE, page, section, source
        retrieved_top_15.append(
            RetrievedChunk(
                embedding_id=embedding.id,
                text=ko.evidence or "",
                score=score,
                community_record_id=embedding.community_record_id,
                knowledge_object_id=embedding.knowledge_object_id,
                source_title=source_title,
                page=ko.page_number,
                section=ko.section_heading,
                heading=ko.title,
            )
        )

    # 4. Context Compression: Gemini Relevance Filter
    filtered_chunks = provider.filter_relevance(question, retrieved_top_15)

    # Select Top 3 (top_k) from the relevant chunks
    return filtered_chunks[:top_k]


def answer_with_evidence(db: Session, provider: AIProvider, question: str, top_k: int = DEFAULT_TOP_K) -> RAGResult:
    retrieved = retrieve_evidence(db=db, provider=provider, question=question, top_k=top_k)
    if not retrieved:
        return RAGResult(
            answer="I couldn't find information about this in the uploaded community records.",
            confidence=0.0,
            citations=[]
        )

    retrieved = _augment_with_graph_context(db=db, retrieved=retrieved, limit=4)

    answer: QueryAnswer = provider.answer_query(question=question, retrieved_chunks=retrieved)
    
    # If the LLM returned no citations or returned the not-found answer, return the fallback
    if not answer.citations or "couldn't find" in answer.answer.lower():
        return RAGResult(
            answer="I couldn't find information about this in the uploaded community records.",
            confidence=0.0,
            citations=[]
        )

    return RAGResult(
        answer=answer.answer,
        confidence=answer.confidence,
        citations=answer.citations,
        why=answer.why,
        evidence=answer.evidence,
        source=answer.source,
        page=answer.page,
        related_policies=answer.related_policies or [],
        related_decisions=answer.related_decisions or []
    )


def _augment_with_graph_context(db: Session, retrieved: list[RetrievedChunk], limit: int = 4) -> list[RetrievedChunk]:
    knowledge_ids = [item.knowledge_object_id for item in retrieved if item.knowledge_object_id is not None]
    if not knowledge_ids:
        return retrieved

    graph_service = KnowledgeGraphService()
    graph = graph_service.build_graph(db=db, public_only=False)
    node_ids = [f"ko:{knowledge_id}" for knowledge_id in knowledge_ids]
    context_items = graph_service.connected_context(graph=graph, node_ids=node_ids, limit=limit)
    if not context_items:
        return retrieved

    synthetic: list[RetrievedChunk] = []
    for idx, (node_id, text) in enumerate(context_items):
        synthetic.append(
            RetrievedChunk(
                embedding_id=-(idx + 1),
                text=text,
                score=0.58,
                community_record_id=None,
                knowledge_object_id=int(node_id.replace("ko:", "")) if node_id.startswith("ko:") else None,
                source_title=f"Graph context {node_id}",
            )
        )

    return retrieved + synthetic
