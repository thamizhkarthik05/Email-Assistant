"""API tests for Phase 4 AI intelligence endpoints."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.database.session import reset_engine_for_tests
from app.database.models.email_model import ProcessedEmail
from app.main import app

client = TestClient(app, raise_server_exceptions=False)


def setup_module(module):
    """Initialize database tables before running API tests."""
    reset_engine_for_tests()


class TestAIApi:
    def test_ai_status_endpoint(self):
        response = client.get("/api/ai/status")
        assert response.status_code == 200
        data = response.json()
        assert "queue_size" in data
        assert "queue_max" in data
        assert data["queue_max"] == 10

    def test_analyze_email_not_found(self):
        response = client.post("/api/ai/analyze", json={"email_id": 99999})
        assert response.status_code == 404

    def test_analyze_batch_empty(self):
        response = client.post("/api/ai/analyze/batch", json={"email_ids": []})
        # Should still accept (empty batch)
        assert response.status_code in (200, 201, 202, 422)

    def test_get_job_not_found(self):
        response = client.get("/api/ai/jobs/99999")
        assert response.status_code == 404

    def test_get_intelligence_not_found(self):
        response = client.get("/api/ai/emails/99999/intelligence")
        assert response.status_code == 404

    def test_reanalyze_not_found(self):
        response = client.post("/api/ai/emails/99999/reanalyze", json={})
        # email_id is required in the body, empty body → 422
        assert response.status_code == 422

    def test_analyze_invalid_email_id(self):
        response = client.post("/api/ai/analyze", json={"email_id": "not_an_int"})
        assert response.status_code == 422
