"""Regression tests for GET /api/email/stats (Issue 2)."""

from fastapi.testclient import TestClient

from app.database.repositories import AttachmentRepository, EmailRepository
from app.database.session import reset_engine_for_tests, session_scope, stable_account_id
from app.main import app

client = TestClient(app)


def _insert_email(session, account_id: str, mailbox: str, uid: str, attachments: int = 0) -> None:
    email_repo = EmailRepository()
    att_repo = AttachmentRepository()
    saved = email_repo.save_processed_email(
        session,
        account_id=account_id,
        mailbox=mailbox,
        uid=uid,
        uid_validity="100",
        message_id=f"<msg-{mailbox}-{uid}@example.com>",
        in_reply_to=None,
        references=None,
        subject=f"Subject {uid}",
        sender_name="Sender",
        sender_email="sender@example.com",
        to_recipients=None,
        cc_recipients=None,
        bcc_recipients=None,
        reply_to=None,
        received_at=None,
        sent_at=None,
        text_body="Hello",
        html_body=None,
        normalized_text_body="Hello",
        body_content_type="text/plain",
        is_read=False,
        has_attachments=attachments > 0,
        thread_id=None,
    )
    for pos in range(attachments):
        att_repo.save_attachment(
            session,
            email_id=saved.id,
            filename=f"file_{pos}.txt",
            content_type="text/plain",
            disposition="attachment",
            size_bytes=123,
            content_id=None,
            is_inline=False,
            position=pos,
        )


def test_stats_empty_database() -> None:
    """Empty database returns 200 with zero counts."""
    reset_engine_for_tests()
    acct = stable_account_id("user@example.com")
    resp = client.get("/api/email/stats", params={"account_id": acct})
    assert resp.status_code == 200
    assert resp.json() == {"total_emails": 0, "total_attachments": 0}


def test_stats_with_four_emails_and_duplicate_idempotency() -> None:
    """Four persisted emails report 4; re-saving duplicates does not inflate count."""
    reset_engine_for_tests()
    acct = stable_account_id("user@example.com")
    with session_scope() as session:
        for uid in ("1", "2", "3", "4"):
            _insert_email(session, acct, "INBOX", uid, attachments=0)

    resp1 = client.get("/api/email/stats", params={"account_id": acct})
    assert resp1.status_code == 200
    assert resp1.json() == {"total_emails": 4, "total_attachments": 0}

    # Simulate duplicate sync re-saving same UIDs
    with session_scope() as session:
        for uid in ("1", "2", "3", "4"):
            _insert_email(session, acct, "INBOX", uid, attachments=0)

    resp2 = client.get("/api/email/stats", params={"account_id": acct, "mailbox": "INBOX"})
    assert resp2.status_code == 200
    assert resp2.json() == {"total_emails": 4, "total_attachments": 0}


def test_stats_with_attachments_and_mailbox_filter() -> None:
    """Attachment counts are summed from persisted EmailAttachment rows and filtered by mailbox."""
    reset_engine_for_tests()
    acct = stable_account_id("user@example.com")
    with session_scope() as session:
        _insert_email(session, acct, "INBOX", "1", attachments=2)
        _insert_email(session, acct, "INBOX", "2", attachments=1)
        _insert_email(session, acct, "Archive", "3", attachments=3)

    resp_all = client.get("/api/email/stats", params={"account_id": acct})
    assert resp_all.status_code == 200
    assert resp_all.json() == {"total_emails": 3, "total_attachments": 6}

    resp_inbox = client.get("/api/email/stats", params={"account_id": acct, "mailbox": "INBOX"})
    assert resp_inbox.status_code == 200
    assert resp_inbox.json() == {"total_emails": 2, "total_attachments": 3}
