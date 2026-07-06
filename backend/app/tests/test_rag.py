import pytest
import re
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import CommunityRecord, Embedding, KnowledgeObject as KnowledgeObjectRow
from app.schemas import KnowledgeObject, KnowledgeObjectType
from app.services.ai_provider import LocalAIProvider, RetrievedChunk
from app.services.document import extract_text_from_pdf
from app.services.knowledge_extraction import extract_knowledge_objects
from app.services.rag_pipeline import retrieve_evidence, answer_with_evidence

def test_document_page_markers_fallback(tmp_path):
    test_file = tmp_path / "test.txt"
    test_file.write_text("[Page 1]\nThis is the first page.\n[Page 2]\nThis is the second page.")
    
    extracted = extract_text_from_pdf(test_file)
    assert "[Page 1]" in extracted
    assert "[Page 2]" in extracted


def test_knowledge_extraction_page_tracking():
    ocr_text = (
        "[Page 1]\n"
        "Rule 1: Guidelines state headphones are strictly NOT allowed.\n"
        "[Page 2]\n"
        "Rule 2: A min i5 processor is a policy requirement."
    )
    kos = extract_knowledge_objects(ocr_text)
    assert len(kos) > 0
    
    # Check that metadata and attributes has page, section, and heading
    headphones_found = False
    processor_found = False
    for ko in kos:
        if "headphones" in ko.summary.lower():
            assert ko.page_number == 1
            assert ko.section_heading == "Rule 1"
            assert "Guidelines" in ko.keywords or "headphones" in ko.keywords
            headphones_found = True
        elif "processor" in ko.summary.lower():
            assert ko.page_number == 2
            assert ko.section_heading == "Rule 2"
            processor_found = True
            
    assert headphones_found or processor_found


def test_rag_pipeline_end_to_end():
    db_engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=db_engine)
    Base.metadata.create_all(db_engine)
    db = Session()

    provider = LocalAIProvider()

    record = CommunityRecord(
        organization_id=1,
        title="Assessment Guidelines",
        original_filename="guidelines.pdf",
        storage_path="uploads/guidelines.pdf",
        extracted_text="[Page 1]\nRule 1: Guidelines state headphones are not allowed.",
        is_public=True
    )
    db.add(record)
    db.flush()

    kos = extract_knowledge_objects(record.extracted_text)
    for ko in kos:
        db_ko = KnowledgeObjectRow(
            organization_id=1,
            community_record_id=record.id,
            object_type=ko.object_type.value,
            title=ko.title,
            summary=ko.summary,
            status=ko.status,
            event_date=ko.date,
            stakeholders=ko.stakeholders,
            confidence=ko.confidence,
            metadata_json=ko.metadata,
            source_snippet=ko.source_snippet,
            is_public=True,
            description=ko.description,
            keywords=ko.keywords,
            page_number=ko.page_number,
            source_document="Assessment Guidelines",
            section_heading=ko.section_heading,
            evidence=ko.evidence,
        )
        db.add(db_ko)
        db.flush()

        embedding = Embedding(
            organization_id=1,
            community_record_id=record.id,
            knowledge_object_id=db_ko.id,
            chunk_index=0,
            chunk_text="Rule 1: Guidelines state headphones are not allowed.",
            embedding_vector=provider.generate_embeddings(["Rule 1: Guidelines state headphones are not allowed."])[0],
            model_name="local",
            dimensions=96
        )
        db.add(embedding)
    db.flush()

    # 1. Test retrieve_evidence (Hybrid and Reranking)
    retrieved = retrieve_evidence(db=db, provider=provider, question="Are headphones allowed?", top_k=3)
    assert len(retrieved) > 0
    assert retrieved[0].page == 1
    assert "Rule 1" in retrieved[0].section
    assert "headphones" in retrieved[0].text.lower()

    # 2. Test answer_with_evidence structured response
    rag_res = answer_with_evidence(db=db, provider=provider, question="Are headphones allowed?")
    assert "headphones" in rag_res.answer.lower()
    assert rag_res.page == 1
    assert "Rule 1" in rag_res.answer
    assert len(rag_res.citations) > 0
    assert rag_res.citations[0].source_title == "Assessment Guidelines"

    # 3. Test not-found fallback answer
    not_found_res = answer_with_evidence(db=db, provider=provider, question="What is the lunch menu?")
    assert not_found_res.answer == "I couldn't find information about this in the uploaded community records."
    assert len(not_found_res.citations) == 0

    db.close()
