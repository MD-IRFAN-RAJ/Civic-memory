import json
import logging
import uuid
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.logging import correlation_id_ctx, CorrelationIdFilter, JsonFormatter
from app.services.monitoring import LocalMonitoringService
from app.dependencies import monitoring_service_dependency, auth_provider_dependency
from app.security import Principal, Role, get_current_principal
from app.services.auth.provider import LocalAuthProvider


def test_json_formatter_and_correlation_id_injection():
    # Setup test stream handler
    import io
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(CorrelationIdFilter())
    
    test_logger = logging.getLogger("test_correlation_logger")
    test_logger.addHandler(handler)
    test_logger.setLevel(logging.INFO)
    test_logger.propagate = False
    
    # 1. Log without correlation ID
    test_logger.info("Normal log line")
    log_output_1 = json.loads(log_capture.getvalue().splitlines()[-1])
    assert log_output_1["message"] == "Normal log line"
    assert "correlation_id" not in log_output_1
    
    # 2. Log with correlation ID set in contextvar
    corr_id = str(uuid.uuid4())
    token = correlation_id_ctx.set(corr_id)
    try:
        test_logger.info("Context-aware log line")
        log_output_2 = json.loads(log_capture.getvalue().splitlines()[-1])
        assert log_output_2["message"] == "Context-aware log line"
        assert log_output_2["correlation_id"] == corr_id
    finally:
        correlation_id_ctx.reset(token)


def test_local_monitoring_service_records_metrics(caplog):
    service = LocalMonitoringService()
    
    with caplog.at_level(logging.INFO, logger="civic_memory.monitoring"):
        service.record_api_latency(method="GET", path="/test", latency_ms=15.4)
        service.record_upload_failure(filename="doc.txt", reason="size limit")
        service.record_ocr_failure(processor_type="pdf", reason="bad layout")
        service.record_ai_latency(model_name="query-model", latency_ms=220.0)
        service.record_embedding_generation(chunk_count=5, dimensions=96)
        service.record_token_usage(model_name="query-model", tokens=250)
        service.record_storage_operation(op_type="read", bytes_count=1024)
        service.record_auth_failure(email="user@test.com", reason="expired token")
        
    messages = [json.loads(r.message) for r in caplog.records if r.name == "civic_memory.monitoring"]
    assert len(messages) == 8
    
    assert messages[0]["metric_name"] == "api_latency"
    assert messages[0]["metric_value"] == 15.4
    assert messages[0]["labels"]["method"] == "GET"
    
    assert messages[1]["metric_name"] == "upload_failure"
    assert messages[1]["labels"]["reason"] == "size limit"
    
    assert messages[4]["metric_name"] == "embeddings_chunks"
    assert messages[4]["metric_value"] == 5
    
    assert messages[7]["metric_name"] == "auth_failure"
    assert messages[7]["labels"]["email"] == "user@test.com"


def test_monitoring_middleware_latency_and_correlation_id(caplog):
    # Setup test monitoring service
    test_monitoring = LocalMonitoringService()
    app.dependency_overrides[monitoring_service_dependency] = lambda: test_monitoring
    
    client = TestClient(app)
    
    with caplog.at_level(logging.INFO):
        res = client.get("/", headers={"X-Correlation-ID": "test-request-correlation-123"})
        assert res.status_code == 200
        
    # Check that the request log was printed and contains the correlation ID
    obs_logs = [json.loads(r.message) for r in caplog.records if r.name == "civic_memory.observability"]
    assert len(obs_logs) > 0
    assert obs_logs[0]["correlation_id"] == "test-request-correlation-123"
    assert obs_logs[0]["path"] == "/"
    
    # Check that custom metrics logged the API latency
    metric_logs = [json.loads(r.message) for r in caplog.records if r.name == "civic_memory.monitoring"]
    assert any(m["metric_name"] == "api_latency" and m["labels"]["path"] == "/" for m in metric_logs)
    
    app.dependency_overrides.clear()


def test_auth_middleware_metric_interceptor(caplog):
    test_monitoring = LocalMonitoringService()
    app.dependency_overrides[monitoring_service_dependency] = lambda: test_monitoring
    
    # Monkeypatch the singleton auth provider instance directly since middleware is instantiated on startup
    auth_provider = auth_provider_dependency()
    original_verify = auth_provider.verify_jwt
    
    async def mock_verify(token: str | None) -> any:
        raise ValueError("Forced test auth failure")
        
    auth_provider.verify_jwt = mock_verify
    
    client = TestClient(app, raise_server_exceptions=False)
    
    try:
        # Sending query endpoint with invalid credentials (must trigger verify_jwt failure)
        res = client.post("/query", json={"question": "test"}, headers={"Authorization": "Bearer bad-token"})
        assert res.status_code == 500
        
        # Verify the auth failure was intercepted and logged to custom metrics
        metric_logs = [json.loads(r.message) for r in caplog.records if r.name == "civic_memory.monitoring"]
        assert any(m["metric_name"] == "auth_failure" and m["labels"]["reason"] == "Forced test auth failure" for m in metric_logs)
    finally:
        # Restore original implementation
        auth_provider.verify_jwt = original_verify
        app.dependency_overrides.clear()
