"""Tests for the sync service (Module 9).

Uses an in-memory SQLite database with real repositories, but mocks the
IMAP/fetch layer with synthetic email fixtures. No network, no real
credentials, no live providers.
"""

from unittest.mock import MagicMock

from app.database.session import reset_engine_for_tests, session_scope, stable_account_id
from app.database.repositories import (
    AttachmentRepository,
    EmailRepository,
    SyncRepository,
)
from app.services.email.email_account_service import email_account_service
from app.services.email.email_exceptions import EmailAuthenticationError
from app.services.email_processing.deduplication_service import DeduplicationService
from app.services.email_processing.sync_service import SyncService
from app.schemas.email_account import EmailAccountConfigureRequest

RAW_EMAIL = (
    b"From: Sender <sender@example.com>\n"
    b"To: Recipient <recipient@example.com>\n"
    b"Subject: Test Sync\n"
    b"Date: Mon, 01 Jan 2024 00:00:00 +0000\n"
    b"Message-ID: <sync1@example.com>\n"
    b"\n"
    b"Sync test body.\n"
)


def _make_sync_service():
    reset_engine_for_tests()
    return SyncService(
        email_repository=EmailRepository(),
        attachment_repository=AttachmentRepository(),
        sync_repository=SyncRepository(),
        deduplication_service=DeduplicationService(EmailRepository()),
    )


def _configure_account(email_address="user@example.com"):
    email_account_service.disconnect()
    email_account_service.configure(EmailAccountConfigureRequest(
        provider="custom",
        email_address=email_address,
        imap_host="imap.example.com",
        imap_port=993,
        imap_security="SSL",
        smtp_host="smtp.example.com",
        smtp_port=465,
        smtp_security="SSL",
        password="app-secret",
    ))


def _patch_imap(monkeypatch, uids=("1",), raw_per_uid=None, uid_validity="123",
                connect_error=None):
    raw_map = raw_per_uid or {uid: RAW_EMAIL for uid in uids}

    imap_instance = MagicMock()
    imap_instance.is_connected.return_value = True
    imap_instance.get_uid_validity.return_value = uid_validity
    imap_instance.fetch_message_raw.side_effect = lambda uid: raw_map.get(uid)
    if connect_error:
        imap_instance.connect.side_effect = connect_error
    else:
        imap_instance.connect.return_value = None

    fetcher_instance = MagicMock()
    fetcher_instance.list_recent_uids.return_value = list(uids)
    fetcher_instance.fetch_raw_message.side_effect = lambda uid: raw_map.get(uid)

    monkeypatch.setattr(
        "app.services.email_processing.sync_service.IMAPService",
        lambda **kwargs: imap_instance,
    )
    monkeypatch.setattr(
        "app.services.email_processing.sync_service.EmailFetcher",
        lambda imap_service: fetcher_instance,
    )
    return imap_instance, fetcher_instance


from unittest.mock import MagicMock  # noqa: E402


def test_sync_new_email(monkeypatch):
    _patch_imap(monkeypatch, uids=("1",))
    svc = _make_sync_service()
    acct = stable_account_id("user@example.com")
    _configure_account()

    result = svc.sync(account_id=acct, mailbox="INBOX")
    assert result.sync_status == "completed"
    assert result.messages_found == 1
    assert result.messages_new == 1
    assert result.messages_skipped == 0

    with session_scope() as session:
        repo = EmailRepository()
        emails = repo.list_emails(session, acct, "INBOX")
        assert len(emails) == 1
        assert emails[0].subject == "Test Sync"
        assert emails[0].uid == "1"
        assert emails[0].text_body == "Sync test body."
        assert emails[0].sender_email == "sender@example.com"

    with session_scope() as session:
        repo = SyncRepository()
        state = repo.get_sync_state(session, acct, "INBOX")
        assert state.sync_status == "completed"
        assert state.last_processed_uid == "1"
        assert state.uid_validity == "123"


def test_sync_duplicate_skipped(monkeypatch):
    _patch_imap(monkeypatch, uids=("1",))
    svc = _make_sync_service()
    acct = stable_account_id("user@example.com")
    _configure_account()

    r1 = svc.sync(account_id=acct, mailbox="INBOX")
    assert r1.messages_new == 1

    r2 = svc.sync(account_id=acct, mailbox="INBOX")
    assert r2.sync_status == "completed"
    assert r2.messages_new == 0
    assert r2.messages_skipped == 1

    with session_scope() as session:
        repo = EmailRepository()
        assert len(repo.list_emails(session, acct, "INBOX")) == 1


def test_sync_uidvalidity_change(monkeypatch):
    svc = _make_sync_service()
    acct = stable_account_id("user@example.com")
    _configure_account()

    _patch_imap(monkeypatch, uids=("1",), uid_validity="123")
    svc.sync(account_id=acct, mailbox="INBOX")

    _patch_imap(monkeypatch, uids=("1",), uid_validity="999")
    r = svc.sync(account_id=acct, mailbox="INBOX")
    assert r.sync_status == "completed"
    assert r.messages_new == 1  # re-processed under new UIDVALIDITY


def test_sync_auth_failure(monkeypatch):
    from app.services.email.email_exceptions import EmailAuthenticationError
    _patch_imap(monkeypatch, uids=("1",),
                connect_error=EmailAuthenticationError(
                    "bad creds", code="authentication_failed"))
    svc = _make_sync_service()
    acct = stable_account_id("user@example.com")
    _configure_account()

    r = svc.sync(account_id=acct, mailbox="INBOX")
    assert r.sync_status == "failed"
    assert "Authentication" in r.error_message


def test_sync_not_configured():
    email_account_service.disconnect()
    svc = _make_sync_service()
    r = svc.sync(account_id=stable_account_id("nobody@example.com"), mailbox="INBOX")
    assert r.sync_status == "failed"
    assert "No email account configured" in r.error_message


def test_sync_empty_mailbox(monkeypatch):
    _patch_imap(monkeypatch, uids=[])
    svc = _make_sync_service()
    acct = stable_account_id("user@example.com")
    _configure_account()

    r = svc.sync(account_id=acct, mailbox="INBOX")
    assert r.sync_status == "completed"
    assert r.messages_found == 0
    assert r.messages_new == 0
