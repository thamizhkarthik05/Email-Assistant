"""Tests for the Phase 3 database foundation and structured email schemas.

All tests use an in-memory SQLite database and synthetic fixtures. No
network, no real credentials, and no live email providers are used.
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.database.session import (
    Base,
    init_db,
    migrate_schema,
    reset_engine_for_tests,
    session_scope,
    stable_account_id,
)
from app.schemas.email_attachment import EmailAttachment
from app.schemas.email_sync import EmailSyncState, SyncResult
from app.schemas.email_thread import EmailThread
from app.schemas.processed_email import (
    EmailRecipient,
    ProcessedEmail,
    ProcessedEmailListItem,
)


# ---------------------------------------------------------------------------
# Stable account identification
# ---------------------------------------------------------------------------


def test_stable_account_id_is_deterministic():
    email = "User@Example.COM"
    first = stable_account_id(email)
    second = stable_account_id(email)
    assert first == second
    assert len(first) == 64  # SHA-256 hex


def test_stable_account_id_normalizes_case():
    assert stable_account_id("A@B.COM") == stable_account_id("a@b.com")


def test_stable_account_id_diffs_for_different_accounts():
    assert stable_account_id("a@b.com") != stable_account_id("c@d.com")


def test_stable_account_id_is_not_the_email():
    # The identifier must not be the raw email address (credential-free).
    email = "user@example.com"
    assert stable_account_id(email) != email


# ---------------------------------------------------------------------------
# Database initialization and session
# ---------------------------------------------------------------------------


def test_init_db_creates_engine():
    engine = init_db(":memory:")
    assert engine is not None
    # Tables exist after init.
    assert "processed_emails" in Base.metadata.tables
    assert "email_attachments" in Base.metadata.tables
    assert "sync_states" in Base.metadata.tables


def test_session_scope_commits_and_closes():
    reset_engine_for_tests()
    with session_scope() as session:
        assert session is not None
    # After the context manager exits, the session should be closed and
    # no transaction should be active.
    assert not session.in_transaction()


def test_session_scope_rolls_back_on_exception():
    reset_engine_for_tests()
    with pytest.raises(RuntimeError):
        with session_scope() as session:
            session.execute(text("SELECT 1"))
            raise RuntimeError("boom")


def test_migrate_schema_is_idempotent():
    reset_engine_for_tests()
    # Running twice should not raise.
    migrate_schema()
    migrate_schema()


# ---------------------------------------------------------------------------
# Pydantic schema validation
# ---------------------------------------------------------------------------


def test_email_recipient_valid():
    r = EmailRecipient(
        display_name="Alice", email_address="alice@example.com", recipient_type="to"
    )
    assert r.email_address == "alice@example.com"
    assert r.recipient_type == "to"


def test_email_recipient_minimal():
    r = EmailRecipient()
    assert r.display_name is None
    assert r.email_address is None
    assert r.recipient_type == "to"


def test_processed_email_minimal():
    email = ProcessedEmail(
        account_id="abc123",
        mailbox="INBOX",
        uid="1",
    )
    assert email.account_id == "abc123"
    assert email.uid == "1"
    assert email.is_read is False
    assert email.has_attachments is False
    assert email.processing_status == "processed"
    assert email.to_recipients == []


def test_processed_email_with_attachments():
    email = ProcessedEmail(
        account_id="abc123",
        mailbox="INBOX",
        uid="1",
        subject="Hello",
        sender_email="sender@example.com",
        attachments=[
            EmailAttachment(
                filename="report.pdf",
                content_type="application/pdf",
                size_bytes=12345,
                is_inline=False,
            )
        ],
    )
    assert len(email.attachments) == 1
    assert email.attachments[0].filename == "report.pdf"
    assert email.has_attachments is False  # field not auto-derived


def test_processed_email_list_item():
    item = ProcessedEmailListItem(
        id=1,
        account_id="abc123",
        mailbox="INBOX",
        uid="1",
        subject="Hello",
        sender_email="sender@example.com",
    )
    assert item.id == 1
    assert item.subject == "Hello"


def test_email_thread():
    thread = EmailThread(
        thread_id="thread-1",
        message_ids=["<a@example.com>", "<b@example.com>"],
        parent_message_id="<a@example.com>",
        latest_message_id="<b@example.com>",
    )
    assert thread.thread_id == "thread-1"
    assert len(thread.message_ids) == 2


def test_email_sync_state():
    state = EmailSyncState(
        account_id="abc123",
        mailbox="INBOX",
        sync_status="syncing",
    )
    assert state.sync_status == "syncing"
    assert state.uid_validity is None


def test_sync_result():
    result = SyncResult(
        account_id="abc123",
        mailbox="INBOX",
        messages_found=10,
        messages_new=3,
        messages_skipped=7,
    )
    assert result.messages_new == 3
    assert result.messages_skipped == 7
