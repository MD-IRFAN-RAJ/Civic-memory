import math
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import KnowledgeObject as KnowledgeObjectRow
from app.models import Embedding
from app.schemas import KnowledgeObject, KnowledgeObjectType
from app.services.ai_provider import LocalAIProvider
from app.services.knowledge_fusion import KnowledgeFusionEngine
from app.services.graph_adapter import NetworkXGraphAdapter
from app.services.knowledge_graph import KnowledgeGraphService


def test_cosine_similarity():
    engine = KnowledgeFusionEngine()
    
    # Perfect alignment
    v1 = [1.0, 0.0, 0.0]
    v2 = [1.0, 0.0, 0.0]
    assert math.isclose(engine._cosine_similarity(v1, v2), 1.0, rel_tol=1e-5)
    
    # Orthogonal
    v3 = [0.0, 1.0, 0.0]
    assert math.isclose(engine._cosine_similarity(v1, v3), 0.0, rel_tol=1e-5)
    
    # Opposite
    v4 = [-1.0, 0.0, 0.0]
    assert math.isclose(engine._cosine_similarity(v1, v4), -1.0, rel_tol=1e-5)
    
    # Empty
    assert engine._cosine_similarity([], [1.0, 2.0]) == 0.0


def test_jaccard_similarity():
    engine = KnowledgeFusionEngine()
    
    left = "The hall renovation project is completed."
    right = "Hall renovation project has finished."
    
    score = engine._jaccard_similarity(left, right)
    assert score > 0.3
    assert engine._jaccard_similarity("", "test") == 0.0


def test_resolve_conflict_status():
    engine = KnowledgeFusionEngine()
    
    assert engine._resolve_conflict_status("pending", "completed") == "completed"
    assert engine._resolve_conflict_status("completed", "pending") == "completed"
    assert engine._resolve_conflict_status("unknown", "approved") == "approved"
    assert engine._resolve_conflict_status("rejected", "pending") == "pending"


def test_confidence_probability_update():
    engine = KnowledgeFusionEngine()
    
    # Test case database setup
    db_engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=db_engine)
    Base.metadata.create_all(db_engine)
    db = Session()
    
    # Target and Incoming confidence: 0.70 and 0.60
    # Combined confidence should be: 1.0 - (1 - 0.70) * (1 - 0.60) = 1.0 - 0.30 * 0.40 = 0.88
    target = KnowledgeObjectRow(
        organization_id=1,
        community_record_id=1,
        object_type="Event",
        title="Hall Renovation",
        summary="Initial plans",
        status="pending",
        confidence=0.70,
        metadata_json={},
        source_snippet="Old snippet"
    )
    incoming = KnowledgeObject(
        object_type=KnowledgeObjectType.EVENT,
        title="Hall Renovation Project",
        summary="Secondary plans",
        status="approved",
        confidence=0.60,
        source_snippet="New snippet"
    )
    
    engine.merge_into(target, incoming, source_label="record:2", similarity=0.91)
    
    assert target.confidence == 0.88
    db.close()


def test_merge_summaries_fallback():
    engine = KnowledgeFusionEngine()
    
    s1 = "Meeting decided to renovate the community hall."
    s2 = "Renovate the community hall."
    
    # Substring check
    assert engine._merge_summaries_fallback(s1, s2) == s1
    
    # Distinct summaries
    s3 = "Hall renovation scheduled for next week."
    merged = engine._merge_summaries_fallback(s1, s3)
    assert s1 in merged
    assert s3 in merged


def test_resolve_and_merge_database():
    db_engine = create_engine("sqlite:///:memory:")
    Session = sessionmaker(bind=db_engine)
    Base.metadata.create_all(db_engine)
    db = Session()

    provider = LocalAIProvider()
    engine = KnowledgeFusionEngine(merge_threshold=0.60)

    # 1. Create a base knowledge object
    base_obj = KnowledgeObjectRow(
        id=1,
        organization_id=1,
        community_record_id=1,
        object_type="Event",
        title="Hall Renovation Project",
        summary="A community project to renovate the town hall roof.",
        status="pending",
        event_date=date(2026, 7, 1),
        stakeholders=["John Doe"],
        confidence=0.70,
        metadata_json={"relationships": []},
        source_snippet="Meeting minutes mention roof renovation."
    )
    db.add(base_obj)
    db.flush()

    # Add embedding vectors for the base object using the local provider's hash function
    vector = provider.generate_embeddings([f"{base_obj.title} {base_obj.summary}"])[0]
    db.add(
        Embedding(
            id=1,
            organization_id=1,
            community_record_id=1,
            knowledge_object_id=1,
            chunk_index=0,
            chunk_text=f"{base_obj.title} {base_obj.summary}",
            embedding_vector=vector,
            model_name="test-model",
            dimensions=len(vector)
        )
    )
    db.flush()

    # 2. Incoming matching object
    incoming_match = KnowledgeObject(
        object_type=KnowledgeObjectType.EVENT,
        title="Town Hall Renovation",
        summary="We will renovate the town hall roof.",
        status="completed",
        date=date(2026, 7, 5),
        stakeholders=["Jane Smith"],
        confidence=0.80,
        metadata={"relationships": [{"target_knowledge_object_id": 2, "type": "part_of"}]},
        source_snippet="Donation report for roof renovation."
    )

    # Resolve duplicates
    match = engine.resolve(db, provider, incoming_match, [base_obj])
    assert match.action == "merge"
    assert match.target.id == base_obj.id
    assert match.similarity > 0.60

    # Merge
    engine.merge_into(base_obj, incoming_match, source_label="record:2", similarity=match.similarity, provider=provider)
    db.add(base_obj)
    db.commit()

    # Verify merged properties
    assert base_obj.status == "completed"
    assert "John Doe" in base_obj.stakeholders
    assert "Jane Smith" in base_obj.stakeholders
    assert base_obj.event_date == date(2026, 7, 5) # Latest date
    assert base_obj.metadata_json["linked_sources"] == ["record:2"]
    
    # Confidences: 0.70 & 0.80 -> 1 - 0.3 * 0.2 = 0.94
    assert base_obj.confidence == 0.94
    
    # Relationships merged
    relationships = base_obj.metadata_json["relationships"]
    assert len(relationships) == 1
    assert relationships[0]["target_knowledge_object_id"] == 2
    assert relationships[0]["type"] == "part_of"

    # Lineage sources tracked
    sources = base_obj.metadata_json["sources"]
    assert len(sources) == 1
    assert sources[0]["community_record_id"] == 2
    assert sources[0]["source_label"] == "record:2"
    assert sources[0]["snippet"] == "Donation report for roof renovation."
    assert sources[0]["confidence"] == 0.80

    db.close()


def test_graph_storage_adapter():
    # Test Graph decopuling
    adapter = NetworkXGraphAdapter()
    
    adapter.add_node("ko:1", "Event", {"title": "Renovation"})
    adapter.add_node("ko:2", "Task", {"title": "Roof repair"})
    adapter.add_edge("ko:1", "ko:2", "has_task")
    
    assert adapter.has_node("ko:1")
    assert adapter.has_node("ko:2")
    assert not adapter.has_node("ko:3")
    
    node = adapter.get_node("ko:1")
    assert node["object_type"] == "Event"
    assert node["title"] == "Renovation"
    
    path = adapter.find_path("ko:1", "ko:2")
    assert path == ["ko:1", "ko:2"]
    
    related = adapter.get_related("ko:1")
    assert len(related) == 1
    assert related[0]["node_id"] == "ko:2"
