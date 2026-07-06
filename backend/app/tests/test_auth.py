import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.auth.provider import LocalAuthProvider, AuthPrincipal
from app.dependencies import auth_provider_dependency
from app.services.provider_registry import get_ai_provider
from app.security import Principal, Role, get_current_principal
from app.services.ai_provider import LocalAIProvider


@pytest.mark.anyio
async def test_local_auth_provider_mock_tokens():
    provider = LocalAuthProvider()
    
    # 1. Google Sign-In
    p_google = await provider.verify_jwt("mock-google-token")
    assert p_google.user_id == "mock-google-uid"
    assert p_google.role == "committee_member"
    assert p_google.is_anonymous is False
    assert p_google.claims["firebase"]["sign_in_provider"] == "google.com"
    
    # 2. Email / Password
    p_email = await provider.verify_jwt("mock-email-token")
    assert p_email.user_id == "mock-email-uid"
    assert p_email.role == "committee_member"
    assert p_email.is_anonymous is False
    assert p_email.claims["firebase"]["sign_in_provider"] == "password"
    
    # 3. Anonymous Sign-In
    p_anon = await provider.verify_jwt("mock-anonymous-token")
    assert p_anon.user_id == "mock-anon-uid"
    assert p_anon.role == "public_user"
    assert p_anon.is_anonymous is True
    assert p_anon.claims["firebase"]["sign_in_provider"] == "anonymous"
    
    # 4. Super Admin
    p_super = await provider.verify_jwt("mock-super-token")
    assert p_super.user_id == "mock-super-uid"
    assert p_super.role == "super_admin"
    assert p_super.is_anonymous is False
    
    # 5. Empty token
    p_empty = await provider.verify_jwt(None)
    assert p_empty.user_id is None
    assert p_empty.role == "public_user"
    assert p_empty.is_anonymous is True


def test_rbac_endpoint_access():
    client = TestClient(app)
    
    # Mock AI provider response for extraction
    class MockAIProvider(LocalAIProvider):
        def extract_knowledge(self, ocr_text: str, max_objects_per_type: int = 5):
            return []
            
    app.dependency_overrides[get_ai_provider] = lambda: MockAIProvider()
    
    # 1. No Authorization header -> should default to public_user (role=0), which fails Member requirement (role=1)
    res = client.post("/knowledge/extract", json={"ocr_text": "sample text"})
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions"
    
    # 2. Anonymous token -> public_user (role=0) -> should fail Member requirement (role=1)
    res = client.post(
        "/knowledge/extract",
        json={"ocr_text": "sample text"},
        headers={"Authorization": "Bearer mock-anonymous-token"}
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions"
    
    # 3. Google authenticated user -> committee_member (role=1) -> should pass Member check
    res = client.post(
        "/knowledge/extract",
        json={"ocr_text": "sample text"},
        headers={"Authorization": "Bearer mock-google-token"}
    )
    assert res.status_code == 200
    assert "knowledge_objects" in res.json()
    
    # 4. Super Admin -> super_admin (role=3) -> should pass Member check (role=1)
    res = client.post(
        "/knowledge/extract",
        json={"ocr_text": "sample text"},
        headers={"Authorization": "Bearer mock-super-token"}
    )
    assert res.status_code == 200
    assert "knowledge_objects" in res.json()
    
    # Clean overrides
    app.dependency_overrides.clear()
