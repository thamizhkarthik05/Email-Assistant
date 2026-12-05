"""API tests for the MailMind AI FastAPI backend (Module 1.5)."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_root_endpoint() -> None:
    """Verify GET / returns application name and Running status."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "application": "MailMind AI",
        "status": "Running",
    }


def test_health_endpoint_healthy_mock() -> None:
    """Verify GET /health reports healthy when Ollama and model are available."""
    mock_health = {
        "reachable": True,
        "model_available": True,
        "model": "qwen2.5:3b",
    }
    with patch("app.main.check_ollama_health", return_value=mock_health):
        response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["llm"] == "qwen2.5:3b"
    assert data["llm_reachable"] is True
    assert data["llm_model_available"] is True


def test_health_endpoint_degraded_when_ollama_down_mock() -> None:
    """Verify GET /health distinguishes app health from unreachable Ollama."""
    mock_health = {
        "reachable": False,
        "model_available": False,
        "model": "qwen2.5:3b",
        "error": "Cannot connect to Ollama",
    }
    with patch("app.main.check_ollama_health", return_value=mock_health):
        response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "degraded"
    assert data["application"] == "running"
    assert data["llm_reachable"] is False
    assert "llm_error" in data


def test_swagger_docs_and_openapi_schema() -> None:
    """Verify Swagger UI (/docs) and OpenAPI schema (/openapi.json) are served."""
    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    assert "Swagger UI" in docs_resp.text

    schema_resp = client.get("/openapi.json")
    assert schema_resp.status_code == 200
    assert schema_resp.json()["info"]["title"] == "MailMind AI"


def test_invalid_route_returns_404() -> None:
    """Verify unknown routes return a 404 JSON error."""
    response = client.get("/nonexistent-route")
    assert response.status_code == 404
    assert response.json()["detail"] == "Not Found"


def test_cors_headers_for_local_react() -> None:
    """Verify CORS allows requests from the Vite dev server origin."""
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


@pytest.mark.integration
def test_health_endpoint_live_ollama() -> None:
    """Integration test: verify GET /health against the live local Ollama server."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["llm"] == "qwen2.5:3b"
    assert data["llm_reachable"] is True
    assert data["llm_model_available"] is True
