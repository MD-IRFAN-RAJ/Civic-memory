import os
import pytest
import gc
from fastapi.testclient import TestClient

from app.main import app
from app.services.analytics import LocalAnalyticsService
from app.dependencies import analytics_service_dependency
from app.security import Principal, Role, require_role

# Temporary SQLite DB path for tests
TEST_DB_PATH = "./test_civic_memory_analytics.db"


@pytest.fixture(scope="module")
def test_analytics_service():
    # Setup clean service
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass
        
    service = LocalAnalyticsService(db_path=TEST_DB_PATH)
    yield service
    
    # Tear down
    gc.collect()
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass


def test_event_ingestion_and_sql_queries(test_analytics_service):
    service = test_analytics_service
    
    # Ingest a registration (community growth)
    asyncio_run(service.ingest_user_registration(user_id=1, organization_id=1, role="committee_member"))
    
    # Ingest uploads
    asyncio_run(service.ingest_upload(record_id=10, organization_id=1, user_id=1, title="notice.pdf", filename="notice.pdf", source_type="pdf"))
    asyncio_run(service.ingest_upload(record_id=11, organization_id=1, user_id=1, title="meeting.pdf", filename="meeting.pdf", source_type="pdf"))
    
    # Ingest knowledge objects (decisions, policies, etc.)
    asyncio_run(service.ingest_knowledge_object(object_id=100, organization_id=1, record_id=10, object_type="Decision", title="Approved Renovation", status="completed", confidence=0.95))
    asyncio_run(service.ingest_knowledge_object(object_id=101, organization_id=1, record_id=10, object_type="Policy", title="Usage Guideline", status="approved", confidence=0.88))
    asyncio_run(service.ingest_knowledge_object(object_id=102, organization_id=1, record_id=11, object_type="Complaint", title="Noise Report", status="pending", confidence=0.72))
    
    # Ingest queries and AI usage events
    asyncio_run(service.ingest_user_query(user_id=1, organization_id=1, query_text="What about the hall?", response_length=150))
    asyncio_run(service.ingest_ai_usage(user_id=1, organization_id=1, model_name="query-model", token_usage=120))
    
    # Verify Community Growth SQL
    growth_results = asyncio_run(service.query(service.community_growth_sql()))
    assert len(growth_results) > 0
    assert growth_results[0]["upload_count"] == 2
    assert growth_results[0]["member_count"] == 1
    
    # Verify Decisions SQL
    decisions_results = asyncio_run(service.query(service.decisions_sql()))
    assert len(decisions_results) == 3
    # Check decision confidence and counts
    for row in decisions_results:
        if row["object_type"] == "Decision":
            assert row["total"] == 1
            assert row["average_confidence"] == 0.95
        elif row["object_type"] == "Complaint":
            assert row["total"] == 1
            assert row["average_confidence"] == 0.72
            
    # Verify Usage SQL
    usage_results = asyncio_run(service.query(service.usage_sql()))
    assert len(usage_results) > 0
    assert usage_results[0]["user_queries"] == 1
    assert usage_results[0]["ai_usage"] == 1
    assert usage_results[0]["tokens"] == 120


def test_analytics_api_endpoints(test_analytics_service):
    # Mock authentication and dependencies
    mock_principal = Principal(user_id="1", email="test@test.com", role=Role.COMMITTEE_MEMBER, claims={"organization_id": 1})
    
    from app.security import get_current_principal
    app.dependency_overrides[analytics_service_dependency] = lambda: test_analytics_service
    app.dependency_overrides[get_current_principal] = lambda: mock_principal
    
    client = TestClient(app)
    
    # Test GET /analytics/community
    res = client.get("/analytics/community")
    assert res.status_code == 200
    data = res.json()
    assert len(data) > 0
    assert "upload_count" in data[0]
    assert "member_count" in data[0]
    
    # Test GET /analytics/decisions
    res = client.get("/analytics/decisions")
    assert res.status_code == 200
    data = res.json()
    assert len(data) > 0
    assert "object_type" in data[0]
    assert "total" in data[0]
    assert "average_confidence" in data[0]
    
    # Test GET /analytics/usage
    res = client.get("/analytics/usage")
    assert res.status_code == 200
    data = res.json()
    assert len(data) > 0
    assert "user_queries" in data[0]
    assert "tokens" in data[0]
    
    # Clean overrides
    app.dependency_overrides.clear()


# Helper to run async methods synchronously inside pytest
def asyncio_run(coro):
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)
