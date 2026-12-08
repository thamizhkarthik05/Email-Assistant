"""FastAPI routes for the MailMind AI email connectivity layer.

Endpoints expose provider configuration, account setup, IMAP/SMTP
connectivity testing, mailbox folders, and inbox metadata. Credentials
are accepted on configure but are never echoed in any response.

Typed :class:`app.services.email.email_exceptions.EmailError` exceptions
raised by the service layer propagate to a centralized exception handler
in ``app.main`` that renders them as safe, credential-free JSON.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.database.session import session_scope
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
from app.schemas.email_sync import EmailSyncState, SyncResult
from app.schemas.processed_email import ProcessedEmail, ProcessedEmailListItem
from app.schemas.email_attachment import EmailAttachment as AttachmentSchema
from app.schemas.email_thread import EmailThread
from app.schemas.email_sync import SyncResult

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


# ------------------------------------------------------------------ #
# Processing API routes (Module 3: Email Processing & Structured Data)
# ------------------------------------------------------------------ #


def _make_email_repo():
    from app.database.repositories.email_repository import EmailRepository
    return EmailRepository()


def _make_sync_repo():
    from app.database.repositories.sync_repository import SyncRepository
    return SyncRepository()


def _make_attachment_repo():
    from app.database.repositories.attachment_repository import AttachmentRepository
    return AttachmentRepository()


def _make_dedup_service(email_repo):
    from app.services.email_processing.deduplication_service import DeduplicationService
    return DeduplicationService(email_repo)


def _make_sync_service(email_repo, attachment_repo, sync_repo, dedup_service):
    from app.services.email_processing.sync_service import SyncService
    return SyncService(
        email_repository=email_repo,
        attachment_repository=attachment_repo,
        sync_repository=sync_repo,
        deduplication_service=dedup_service,
    )


@router.post(
    "/sync",
    response_model=SyncResult,
    summary="Synchronize email mailbox",
)
def sync_mailbox(
    account_id: str = Query(..., description="Stable account identifier (SHA-256 hash)"),
    mailbox: str = Query("INBOX", description="Mailbox folder name"),
    batch_size: int = Query(50, ge=1, le=500),
) -> SyncResult:
    """Trigger incremental synchronization for one account/mailbox.

    Fetches new messages, parses MIME content, extracts headers/attachments/bodies,
    normalizes into structured models, detects duplicates, and persists to the
    local SQLite database. Idempotent: already-processed messages are skipped.

    Returns a :class:`SyncResult` with counts of found/new/skipped messages.
    """
    # Ensure account is configured; if not, return a structured failure.
    config = email_account_service.get_imap_config()
    if not config:
        return SyncResult(
            account_id=account_id,
            mailbox=mailbox,
            sync_status="failed",
            error_message="No email account configured.",
        )

    email_repo = _make_email_repo()
    attachment_repo = _make_attachment_repo()
    sync_repo = _make_sync_repo()
    dedup_service = _make_dedup_service(email_repo)
    svc = _make_sync_service(email_repo, attachment_repo, sync_repo, dedup_service)

    return svc.sync(
        account_id=account_id,
        mailbox=mailbox,
        batch_size=batch_size,
    )


@router.get(
    "/processed",
    summary="List processed emails with pagination",
)
def list_processed_emails(
    account_id: str = Query(..., description="Stable account identifier"),
    mailbox: str = Query("INBOX", description="Mailbox folder name"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """List processed emails for one account/mailbox with pagination.

    Returns summaries of processed emails. Use ``GET /api/email/processed/{id}``
    for full records including body content.
    """
    with session_scope() as session:
        email_repo = _make_email_repo()
        emails = email_repo.list_emails(session, account_id, mailbox, limit=limit, offset=offset)
        # Build list item summaries
        items = []
        for email in emails:
            items.append(
                ProcessedEmailListItem(
                    id=email.id,
                    account_id=email.account_id,
                    mailbox=email.mailbox,
                    uid=email.uid,
                    message_id=email.message_id,
                    subject=email.subject,
                    sender_name=email.sender_name,
                    sender_email=email.sender_email,
                    received_at=email.received_at,
                    is_read=email.is_read,
                    has_attachments=email.has_attachments,
                    thread_id=email.thread_id,
                    processing_status=email.processing_status,
                )
            )
        return items


@router.get(
    "/processed/{email_id}",
    response_model=ProcessedEmail,
    summary="Get a processed email by ID",
)
def get_processed_email(
    email_id: int,
) -> ProcessedEmail:
    """Retrieve a single processed email record by its database ID.

    Returns the full :class:`ProcessedEmail` schema including body content,
    attachments list, and thread information.
    """
    with session_scope() as session:
        email_repo = _make_email_repo()
        email = email_repo.get_email_by_id(session, email_id)
        if not email:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Email not found")
        return email


@router.get(
    "/processed/{email_id}/attachments",
    response_model=List[AttachmentSchema],
    summary="Get attachments for a processed email",
)
def get_email_attachments(
    email_id: int,
) -> List[AttachmentSchema]:
    """Return attachment metadata for a processed email.

    Attachment binaries are never included; only metadata (filename, size,
    content type, disposition, etc.) is returned.
    """
    with session_scope() as session:
        email_repo = _make_email_repo()
        attachments = email_repo.get_attachments(session, email_id)
        # Convert ORM models to Pydantic schemas
        result = []
        for att in attachments:
            result.append(
                AttachmentSchema(
                    id=att.id,
                    filename=att.filename,
                    content_type=att.content_type,
                    disposition=att.disposition,
                    size_bytes=att.size_bytes,
                    content_id=att.content_id,
                    is_inline=att.is_inline,
                )
            )
        return result


@router.get(
    "/processed/{email_id}/thread",
    response_model=EmailThread,
    summary="Get thread relationship info for an email",
)
def get_email_thread(
    email_id: int,
) -> EmailThread:
    """Return thread relationship information for a processed email.

    Provides the thread_id, parent Message-ID (In-Reply-To), and the
    latest Message-ID in the thread.
    """
    with session_scope() as session:
        email_repo = _make_email_repo()
        email = email_repo.get_email_by_id(session, email_id)
        if not email:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Email not found")
        # Build thread schema from email model fields.
        return EmailThread(
            thread_id=email.thread_id or "",
            message_ids=[email.message_id] if email.message_id else [],
            parent_message_id=email.in_reply_to,
            latest_message_id=email.message_id,
        )


@router.get(
    "/sync/status",
    response_model=EmailSyncState,
    summary="Get synchronization state for account/mailbox",
)
def get_sync_status(
    account_id: str = Query(..., description="Stable account identifier"),
    mailbox: str = Query("INBOX", description="Mailbox folder name"),
) -> EmailSyncState:
    """Return the current synchronization state for one account/mailbox.

    Shows last UIDVALIDITY, last processed UID, sync status, and error
    message if the last sync failed.
    """
    with session_scope() as session:
        sync_repo = _make_sync_repo()
        state = sync_repo.get_sync_state(session, account_id, mailbox)
        if not state:
            # Return a default idle state.
            return EmailSyncState(
                account_id=account_id,
                mailbox=mailbox,
                uid_validity=None,
                last_processed_uid=None,
                last_sync_at=None,
                sync_status="idle",
                error_message=None,
            )
        return EmailSyncState(
            account_id=state.account_id,
            mailbox=state.mailbox,
            uid_validity=state.uid_validity,
            last_processed_uid=state.last_processed_uid,
            last_sync_at=state.last_sync_at,
            sync_status=state.sync_status,
            error_message=state.error_message,
        )


@router.get(
    "/stats",
    summary="Get processing statistics",
)
def get_stats(
    account_id: str = Query(..., description="Stable account identifier"),
    mailbox: Optional[str] = Query(default=None, description="Optional mailbox filter"),
) -> dict:
    """Return processing statistics for one account.

    Includes total emails and attachment counts calculated from persisted records.
    """
    with session_scope() as session:
        from app.database.repositories import EmailRepository, AttachmentRepository
        email_repo = EmailRepository()
        att_repo = AttachmentRepository()
        total = email_repo.count_emails(session, account_id, mailbox=mailbox)
        att_count = att_repo.count_attachments_for_account(
            session, account_id, mailbox=mailbox
        )
        return {
            "total_emails": total,
            "total_attachments": att_count,
        }