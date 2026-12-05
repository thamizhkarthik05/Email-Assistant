"""API tests for the MailMind AI email connectivity routes (Module 6).

Tests use TestClient plus a mocked ``email_account_service`` singleton, so
no network and no real credentials are involved. Assertions verify status
codes, response shape, and that credentials never leak into responses.
"""

from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.email_account import (
    EmailAccountConfigureResponse,
    EmailConnectionStatus,
    DisconnectResponse,
    ProviderInfo,
)
from app.schemas.email import EmailMetadata, FolderInfo
from app.services.email.email_exceptions import (
    EmailConfigurationError,
    MissingCredentialsError,
    MessageNotFoundError,
    IMAPConnectionError,
)

client = TestClient(app, raise_server_exceptions=False)


def _mock_service():
    svc = MagicMock()
    svc.configure.return_value = EmailAccountConfigureResponse(
        provider="gmail",
        email_address="user@example.com",
        imap_configured=True,
        smtp_configured=True,
        message="Account configured.",
    )
    svc.test_imap.return_value = True
    svc.test_smtp.return_value = True
    svc.get_status.return_value = EmailConnectionStatus(
        configured=True,
        email_address="user@example.com",
        provider="gmail",
        imap_connected=True,
        smtp_connected=True,
        imap_reachable=True,
        smtp_reachable=True,
        last_error=None,
    )
    svc.list_folders.return_value = [
        FolderInfo(name="INBOX", readonly=False),
        FolderInfo(name="Archive", readonly=True),
    ]
    svc.fetch_recent.return_value = [
        EmailMetadata(uid="1", subject="Hello", sender="a@b.com", read=False)
    ]
    svc.get_message_metadata.return_value = EmailMetadata(
        uid="42", subject="Receipt", sender="store@b.com", read=True
    )
    svc.disconnect.return_value = DisconnectResponse(
        disconnected=True, message="Disconnected."
    )
    return svc


# ---------------------------------------------------------------- providers

def test_providers_endpoint_returns_non_sensitive_metadata():
    response = client.get("/api/email/providers")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 4
    names = {p["name"] for p in data}
    assert names == {"gmail", "outlook", "yahoo", "custom"}
    for p in data:
        ProviderInfo(**p)  # validates schema shape
        assert "password" not in p
        assert "credential" not in p


# ---------------------------------------------------------------- configure

def test_configure_account_success():
    with patch("app.api.email_routes.email_account_service", _mock_service()):
        response = client.post(
            "/api/email/configure",
            json={
                "provider": "gmail",
                "email_address": "User@Example.COM",
                "password": "app-secret-123",
            },
        )
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "gmail"
    assert data["email_address"] == "user@example.com"
    assert data["imap_configured"] is True
    assert data["smtp_configured"] is True
    # Password never echoed.
    assert "app-secret-123" not in str(data)
    assert "password" not in data


def test_configure_invalid_email():
    with patch("app.api.email_routes.email_account_service", _mock_service()):
        response = client.post(
            "/api/email/configure",
            json={"provider": "gmail", "email_address": "not-an-email", "password": "pw"},
        )
    assert response.status_code == 422  # Pydantic validation error


def test_configure_unsupported_provider():
    svc = _mock_service()
    svc.configure.side_effect = EmailConfigurationError(
        "Unsupported email provider: nope", code="unsupported_provider"
    )
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.post(
            "/api/email/configure",
            json={"provider": "nope", "email_address": "a@b.com", "password": "pw"},
        )
    assert response.status_code == 400
    data = response.json()
    assert data["error"] == "unsupported_provider"
    assert "password" not in str(data)


# ---------------------------------------------------------------- imap / smtp tests

def test_test_imap_success():
    svc = _mock_service()
    svc.test_imap.return_value = True
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.post("/api/email/test/imap")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_test_imap_failure():
    svc = _mock_service()
    svc.test_imap.side_effect = IMAPConnectionError("boom", code="imap_connection_failed")
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.post("/api/email/test/imap")
    assert response.status_code == 400
    assert response.json()["error"] == "imap_connection_failed"


def test_test_smtp_success():
    svc = _mock_service()
    svc.test_smtp.return_value = True
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.post("/api/email/test/smtp")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_test_smtp_failure():
    svc = _mock_service()
    svc.test_smtp.side_effect = MissingCredentialsError("pw required", code="missing_password")
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.post("/api/email/test/smtp")
    assert response.status_code == 400
    assert response.json()["error"] == "missing_password"


# ---------------------------------------------------------------- status

def test_status_not_configured():
    # No mock: singleton is fresh (not configured).
    response = client.get("/api/email/status")
    assert response.status_code == 200
    data = response.json()
    assert data["configured"] is False
    assert data["email_address"] is None
    assert "password" not in data


def test_status_configured():
    svc = _mock_service()
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.get("/api/email/status")
    assert response.status_code == 200
    data = response.json()
    assert data["configured"] is True
    assert data["email_address"] == "user@example.com"
    assert data["imap_connected"] is True
    assert "password" not in data


# ---------------------------------------------------------------- folders / inbox

def test_folders_requires_connection():
    svc = _mock_service()
    svc.list_folders.side_effect = IMAPConnectionError("no session", code="not_connected")
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.get("/api/email/folders")
    assert response.status_code == 400
    assert response.json()["error"] == "not_connected"


def test_inbox_endpoint():
    svc = _mock_service()
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.get("/api/email/inbox?limit=5")
    assert response.status_code == 200
    data = response.json()
    assert data["total_returned"] == 1
    assert data["limit"] == 5
    assert data["messages"][0]["uid"] == "1"


def test_inbox_message_success():
    svc = _mock_service()
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.get("/api/email/inbox/42")
    assert response.status_code == 200
    data = response.json()
    assert data["uid"] == "42"
    assert data["subject"] == "Receipt"


def test_inbox_message_not_found():
    svc = _mock_service()
    svc.get_message_metadata.side_effect = MessageNotFoundError("missing", code="message_not_found")
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.get("/api/email/inbox/999")
    assert response.status_code == 404
    assert response.json()["error"] == "message_not_found"


# ---------------------------------------------------------------- disconnect

def test_disconnect_endpoint():
    svc = _mock_service()
    with patch("app.api.email_routes.email_account_service", svc):
        response = client.delete("/api/email/disconnect")
    assert response.status_code == 200
    data = response.json()
    assert data["disconnected"] is True
    svc.disconnect.assert_called_once()


# ---------------------------------------------------------------- unknown route

def test_unknown_email_route_returns_404():
    response = client.get("/api/email/no-such-endpoint")
    assert response.status_code == 404
