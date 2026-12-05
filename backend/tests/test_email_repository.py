"""Tests for the database repositories (Module 7).

All tests use an in-memory SQLite database and synthetic data. No network,
no real credentials, no live providers.
"""

from datetime import datetime, timezone

import pytest

from app.database.session import (
    init_db,
    reset_engine_for_tests,
    session_scope,
    stable_account_id,
)
from app.database.repositories.email_repository import EmailRepository
from app.database.repositories.attachment_repository import AttachmentRepository
from app.database.repositories.sync_repository import SyncRepository


def test_save_and_get_email_by_id():
    reset_engine_for_tests()
    repo = EmailRepository()
    with session_scope() as session:
        email = repo.save_processed_email(
            session,
            account_id=stable_account_id("a@b.com"),
            mailbox="INBOX",
            uid="1",
            uid_validity="123",
            message_id="<m1@example.com>",
            in_reply_to=None,
            references=None,
            subject="Hello",
            sender_name="Alice",
            sender_email="alice@example.com",
            to_recipients=None,
            cc_recipients=None,
            bcc_recipients=None,
            reply_to=None,
            received_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
            sent_at=None,
            text_body="body",
            html_body=None,
            normalized_text_body="body",
            body_content_type="text/plain",
            is_read=False,
            has_attachments=False,
            thread_id="<m1@example.com>",
        )
        assert email.id is not None

        fetched = repo.get_email_by_id(session, email.id)
        assert fetched is not None
        assert fetched.uid == "1"
        assert fetched.subject == "Hello"


def test_save_email_is_idempotent_by_uid():
    reset_engine_for_tests()
    repo = EmailRepository()
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        repo.save_processed_email(
            session,
            account_id=acct, mailbox="INBOX", uid="1", uid_validity="123",
            message_id="<m1@example.com>", in_reply_to=None, references=None,
            subject="First", sender_name=None, sender_email=None,
            to_recipients=None, cc_recipients=None, bcc_recipients=None,
            reply_to=None, received_at=None, sent_at=None,
            text_body="first", html_body=None, normalized_text_body="first",
            body_content_type="text/plain", is_read=False,
            has_attachments=False, thread_id=None,
        )
        updated = repo.save_processed_email(
            session,
            account_id=acct, mailbox="INBOX", uid="1", uid_validity="123",
            message_id="<m1-updated@example.com>", in_reply_to=None, references=None,
            subject="Second", sender_name=None, sender_email=None,
            to_recipients=None, cc_recipients=None, bcc_recipients=None,
            reply_to=None, received_at=None, sent_at=None,
            text_body="second", html_body=None, normalized_text_body="second",
            body_content_type="text/plain", is_read=True,
            has_attachments=True, thread_id=None,
        )
        assert updated.id == 1  # same row, updated
        assert updated.subject == "Second"
        assert updated.text_body == "second"
        assert updated.is_read is True

        # Only one row exists.
        all_emails = repo.list_emails(session, acct, "INBOX")
        assert len(all_emails) == 1


def test_same_uid_different_mailbox_is_not_duplicate():
    reset_engine_for_tests()
    repo = EmailRepository()
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        repo.save_processed_email(
            session,
            account_id=acct, mailbox="INBOX", uid="1", uid_validity="123",
            message_id="<m1@example.com>", in_reply_to=None, references=None,
            subject="Inbox", sender_name=None, sender_email=None,
            to_recipients=None, cc_recipients=None, bcc_recipients=None,
            reply_to=None, received_at=None, sent_at=None,
            text_body="a", html_body=None, normalized_text_body="a",
            body_content_type="text/plain", is_read=False,
            has_attachments=False, thread_id=None,
        )
        repo.save_processed_email(
            session,
            account_id=acct, mailbox="Archive", uid="1", uid_validity="123",
            message_id="<m1@example.com>", in_reply_to=None, references=None,
            subject="Archive", sender_name=None, sender_email=None,
            to_recipients=None, cc_recipients=None, bcc_recipients=None,
            reply_to=None, received_at=None, sent_at=None,
            text_body="b", html_body=None, normalized_text_body="b",
            body_content_type="text/plain", is_read=False,
            has_attachments=False, thread_id=None,
        )
        assert len(repo.list_emails(session, acct, "INBOX")) == 1
        assert len(repo.list_emails(session, acct, "Archive")) == 1


def test_list_emails_pagination():
    reset_engine_for_tests()
    repo = EmailRepository()
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        for i in range(5):
            repo.save_processed_email(
                session,
                account_id=acct, mailbox="INBOX", uid=str(i), uid_validity="123",
                message_id=f"<m{i}@example.com>", in_reply_to=None, references=None,
                subject=f"Subject {i}", sender_name=None, sender_email=None,
                to_recipients=None, cc_recipients=None, bcc_recipients=None,
                reply_to=None, received_at=None, sent_at=None,
                text_body=f"body {i}", html_body=None, normalized_text_body=f"body {i}",
                body_content_type="text/plain", is_read=False,
                has_attachments=False, thread_id=None,
            )
        first = repo.list_emails(session, acct, "INBOX", limit=2, offset=0)
        assert len(first) == 2
        second = repo.list_emails(session, acct, "INBOX", limit=2, offset=2)
        assert len(second) == 2
        assert first[0].uid != second[0].uid


def test_get_email_by_message_id():
    reset_engine_for_tests()
    repo = EmailRepository()
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        repo.save_processed_email(
            session,
            account_id=acct, mailbox="INBOX", uid="1", uid_validity="123",
            message_id="<unique@example.com>", in_reply_to=None, references=None,
            subject="Hi", sender_name=None, sender_email=None,
            to_recipients=None, cc_recipients=None, bcc_recipients=None,
            reply_to=None, received_at=None, sent_at=None,
            text_body="body", html_body=None, normalized_text_body="body",
            body_content_type="text/plain", is_read=False,
            has_attachments=False, thread_id=None,
        )
        found = repo.get_email_by_message_id(session, "<unique@example.com>")
        assert found is not None
        assert found.uid == "1"
        not_found = repo.get_email_by_message_id(session, "<none@example.com>")
        assert not_found is None


def test_update_processing_status():
    reset_engine_for_tests()
    repo = EmailRepository()
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        email = repo.save_processed_email(
            session,
            account_id=acct, mailbox="INBOX", uid="1", uid_validity="123",
            message_id="<m@example.com>", in_reply_to=None, references=None,
            subject="Hi", sender_name=None, sender_email=None,
            to_recipients=None, cc_recipients=None, bcc_recipients=None,
            reply_to=None, received_at=None, sent_at=None,
            text_body="body", html_body=None, normalized_text_body="body",
            body_content_type="text/plain", is_read=False,
            has_attachments=False, thread_id=None,
        )
        updated = repo.update_processing_status(
            session, email.id, "failed", "connection lost"
        )
        assert updated is not None
        assert updated.processing_status == "failed"
        assert updated.processing_error == "connection lost"

        nonexistent = repo.update_processing_status(session, 99999, "failed", "x")
        assert nonexistent is None


def test_get_attachments():
    reset_engine_for_tests()
    email_repo = EmailRepository()
    att_repo = AttachmentRepository()
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        email = email_repo.save_processed_email(
            session,
            account_id=acct, mailbox="INBOX", uid="1", uid_validity="123",
            message_id="<m@example.com>", in_reply_to=None, references=None,
            subject="Hi", sender_name=None, sender_email=None,
            to_recipients=None, cc_recipients=None, bcc_recipients=None,
            reply_to=None, received_at=None, sent_at=None,
            text_body="body", html_body=None, normalized_text_body="body",
            body_content_type="text/plain", is_read=False,
            has_attachments=True, thread_id=None,
        )
        att_repo.save_attachment(
            session,
            email_id=email.id, filename="a.pdf", content_type="application/pdf",
            disposition="attachment", size_bytes=100, content_id=None,
            is_inline=False, position=0,
        )
        att_repo.save_attachment(
            session,
            email_id=email.id, filename="b.png", content_type="image/png",
            disposition="inline", size_bytes=200, content_id="<img>",
            is_inline=True, position=1,
        )
        attachments = att_repo.get_attachments_for_email(session, email.id)
        assert len(attachments) == 2
        assert attachments[0].filename == "a.pdf"
        assert attachments[1].filename == "b.png"
        assert attachments[1].is_inline is True


def test_sync_state_crud():
    reset_engine_for_tests()
    repo = SyncRepository()
    acct = stable_account_id("a@b.com")
    with session_scope() as session:
        # Initially none.
        assert repo.get_sync_state(session, acct, "INBOX") is None

        state = repo.mark_sync_started(session, acct, "INBOX")
        assert state.sync_status == "syncing"

        state = repo.mark_sync_completed(
            session, acct, "INBOX", uid_validity="456", last_processed_uid="100"
        )
        assert state.sync_status == "completed"
        assert state.uid_validity == "456"
        assert state.last_processed_uid == "100"
        assert state.last_sync_at is not None
        assert state.error_message is None

        # Mark failed.
        state = repo.mark_sync_failed(session, acct, "INBOX", "timeout")
        assert state.sync_status == "failed"
        assert state.error_message == "timeout"
