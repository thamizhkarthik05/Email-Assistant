"""Tests for the deduplication service (Module 8).

All tests use an in-memory SQLite database and synthetic data. No network,
no real credentials.
"""

import pytest

from app.database.session import reset_engine_for_tests, session_scope, stable_account_id
from app.database.repositories.email_repository import EmailRepository
from app.services.email_processing.deduplication_service import (
    DeduplicationService,
)


def _save_email(session, repo, acct, uid, message_id, mailbox="INBOX",
                uid_validity="123", subject="Hello"):
    return repo.save_processed_email(
        session,
        account_id=acct, mailbox=mailbox, uid=uid, uid_validity=uid_validity,
        message_id=message_id, in_reply_to=None, references=None,
        subject=subject, sender_name=None, sender_email=None,
        to_recipients=None, cc_recipients=None, bcc_recipients=None,
        reply_to=None, received_at=None, sent_at=None,
        text_body="body", html_body=None, normalized_text_body="body",
        body_content_type="text/plain", is_read=False,
        has_attachments=False, thread_id=None,
    )


def test_new_email_should_process():
    reset_engine_for_tests()
    dedup = DeduplicationService(EmailRepository())
    with session_scope() as session:
        result = dedup.check(
            session,
            account_id=stable_account_id("a@b.com"),
            mailbox="INBOX", uid_validity="123", uid="1", message_id="<m1@example.com>",
        )
        assert result.should_process is True
        assert result.reason == "new"


def test_duplicate_uid_is_skipped():
    reset_engine_for_tests()
    dedup = DeduplicationService(EmailRepository())
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        _save_email(session, repo := EmailRepository(), acct, "1", "<m1@example.com>")
        result = dedup.check(
            session,
            account_id=acct, mailbox="INBOX", uid_validity="123", uid="1",
            message_id="<m1@example.com>",
        )
        assert result.should_process is False
        assert result.reason == "duplicate_uid"


def test_same_uid_different_mailbox_is_not_duplicate():
    reset_engine_for_tests()
    dedup = DeduplicationService(EmailRepository())
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        repo = EmailRepository()
        _save_email(session, repo, acct, "1", "<m1@example.com>", mailbox="INBOX")
        result = dedup.check(
            session,
            account_id=acct, mailbox="Archive", uid_validity="123", uid="1",
            message_id="<m1@example.com>",
        )
        assert result.should_process is True


def test_different_uid_validity_is_not_duplicate():
    reset_engine_for_tests()
    dedup = DeduplicationService(EmailRepository())
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        repo = EmailRepository()
        _save_email(session, repo, acct, "1", "<m1@example.com>", uid_validity="123")
        result = dedup.check(
            session,
            account_id=acct, mailbox="INBOX", uid_validity="999", uid="1",
            message_id="<m1@example.com>",
        )
        assert result.should_process is True


def test_message_id_signal_logged_but_still_processes():
    reset_engine_for_tests()
    dedup = DeduplicationService(EmailRepository())
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        repo = EmailRepository()
        _save_email(session, repo, acct, "1", "<shared-msg@example.com>")
        # Same message_id, different uid -> still process (possible duplicate only).
        result = dedup.check(
            session,
            account_id=acct, mailbox="INBOX", uid_validity="123", uid="2",
            message_id="<shared-msg@example.com>",
        )
        assert result.should_process is True
        assert result.reason == "new"


def test_no_message_id_still_processes():
    reset_engine_for_tests()
    dedup = DeduplicationService(EmailRepository())
    with session_scope() as session:
        result = dedup.check(
            session,
            account_id=stable_account_id("a@b.com"),
            mailbox="INBOX", uid_validity="123", uid="1", message_id=None,
        )
        assert result.should_process is True
