"""FastAPI routes for the MailMind AI email connectivity layer.

Endpoints expose provider configuration, account setup, IMAP/SMTP
connectivity testing, mailbox folders, and inbox metadata. Credentials
are accepted on configure but are never echoed in any response.

Typed :class:`app.services.email.email_exceptions.EmailError` exceptions
raised by the service layer propagate to a centralized exception handler
in ``app.main`` that renders them as safe, credential-free JSON.
"""

from typing import List

from fastapi import APIRouter

from app.services.email.email_account_service import email_account_service
from app.services.email.email_config import list_providers
from app.schemas.email import EmailMetadata, FolderInfo, InboxListResponse
from app.schemas.email_account import (
    DisconnectResponse,
    EmailAccountConfigureRequest,
    EmailAccountConfigureResponse,
    EmailConnectionStatus,
    ProviderInfo,
)

router = APIRouter(prefix="/api/email", tags=["Email"])


@router.get("/providers", response_model=List[ProviderInfo], summary="List supported email providers")
def list_providers_endpoint():
    """Return non-sensitive provider metadata for the frontend.

    No credentials or secrets are returned.
    """
    raw = list_providers()
    return [ProviderInfo(**item) for item in raw]


@router.post(
    "/configure",
    response_model=EmailAccountConfigureResponse,
    summary="Configure an email account",
)
def configure_account(request: EmailAccountConfigureRequest):
    """Validate and store an email account configuration (in memory only).

    The password is accepted on input but is never returned or logged.
    """
    return email_account_service.configure(request)


@router.post("/test/imap", summary="Test IMAP connectivity and authentication")
def test_imap():
    """Test IMAP connection and authentication for the configured account.

    Returns ``{"ok": true}`` on success. No email is read during the test
    beyond authenticating the session.
    """
    ok = email_account_service.test_imap()
    return {"ok": bool(ok)}


@router.post("/test/smtp", summary="Test SMTP connectivity and authentication")
def test_smtp():
    """Test SMTP connection and authentication for the configured account.

    Performs connect + authenticate + NOOP only. No email is submitted or
    delivered.
    """
    ok = email_account_service.test_smtp()
    return {"ok": bool(ok)}


@router.get("/status", response_model=EmailConnectionStatus, summary="Get email connection status")
def get_status():
    """Return the configured account's connection status (no credentials)."""
    return email_account_service.get_status()


@router.get("/folders", response_model=List[FolderInfo], summary="List IMAP mailbox folders")
def list_folders():
    """Return available mailbox folders for the configured account."""
    return email_account_service.list_folders()


@router.get("/inbox", response_model=InboxListResponse, summary="List recent inbox message metadata")
def get_inbox(limit: int = 10):
    """Return metadata for a limited number of recent inbox messages.

    Headers only; message bodies are not downloaded in this phase.
    """
    if limit < 1:
        limit = 1
    if limit > 200:
        limit = 200
    messages = email_account_service.fetch_recent(limit=limit)
    return InboxListResponse(
        messages=messages,
        total_returned=len(messages),
        limit=limit,
    )


@router.get("/inbox/{uid}", response_model=EmailMetadata, summary="Get metadata for one inbox message")
def get_inbox_message(uid: str):
    """Return metadata for a single inbox message identified by IMAP UID."""
    return email_account_service.get_message_metadata(uid)


@router.delete("/disconnect", response_model=DisconnectResponse, summary="Disconnect and clear account")
def disconnect_account():
    """Close live IMAP/SMTP connections and clear credentials from memory."""
    return email_account_service.disconnect()
