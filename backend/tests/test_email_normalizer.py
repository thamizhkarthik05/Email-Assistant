"""Tests for email normalization (Module 6).

All tests use synthetic inputs. No network, no real credentials.
"""

from app.services.email_processing.body_extractor import ExtractedBodies
from app.services.email_processing.email_normalizer import normalize_email
from app.services.email_processing.mime_parser import (
    EmailPart,
    ParsedEmail,
)
from app.services.email_processing.attachment_processor import AttachmentInfo


def _parsed_email(parts) -> ParsedEmail:
    return ParsedEmail(
        raw_bytes=b"",
        message=None,
        is_multipart=len(parts) > 1,
        content_type="multipart/mixed",
        charset="utf-8",
        parts=parts,
        parse_warnings=[],
    )


def _bodies(text_body="Hello body", html_body=None, normalized=None,
            content_type="text/plain") -> ExtractedBodies:
    return ExtractedBodies(
        text_body=text_body,
        html_body=html_body,
        normalized_text_body=normalized or text_body,
        body_content_type=content_type,
    )


def test_normalize_email_minimal():
    parsed = _parsed_email([])
    headers = {
        "sender_name": "Alice",
        "sender_email": "alice@example.com",
        "to_recipients": [],
        "cc_recipients": [],
        "bcc_recipients": [],
        "subject": "Hi",
        "message_id": "<m1@example.com>",
        "in_reply_to": None,
        "references": [],
        "reply_to": None,
        "sent_at": None,
        "received_at": None,
    }
    bodies = _bodies()
    thread_info = {
        "thread_id": "<m1@example.com>",
        "parent_message_id": None,
        "latest_message_id": "<m1@example.com>",
        "message_ids": ["<m1@example.com>"],
    }
    attachments = []

    email = normalize_email(
        parsed_email=parsed,
        headers=headers,
        bodies=bodies,
        attachments=attachments,
        thread_info=thread_info,
        account_id="acct123",
        mailbox="INBOX",
        uid="1",
        uid_validity="123",
        is_read=False,
    )

    assert email.account_id == "acct123"
    assert email.mailbox == "INBOX"
    assert email.uid == "1"
    assert email.uid_validity == "123"
    assert email.subject == "Hi"
    assert email.sender_name == "Alice"
    assert email.sender_email == "alice@example.com"
    assert email.message_id == "<m1@example.com>"
    assert email.text_body == "Hello body"
    assert email.body_content_type == "text/plain"
    assert email.is_read is False
    assert email.has_attachments is False
    assert email.thread_id == "<m1@example.com>"
    assert email.processing_status == "processed"
    assert email.processing_error is None


def test_normalize_email_with_attachments():
    parsed = _parsed_email([])
    headers = {
        "sender_name": None,
        "sender_email": None,
        "to_recipients": [],
        "cc_recipients": [],
        "bcc_recipients": [],
        "subject": None,
        "message_id": None,
        "in_reply_to": None,
        "references": [],
        "reply_to": None,
        "sent_at": None,
        "received_at": None,
    }
    bodies = _bodies()
    attachments = [
        AttachmentInfo(
            filename="report.pdf",
            content_type="application/pdf",
            disposition="attachment",
            size_bytes=100,
            content_id=None,
            is_inline=False,
            position=1,
            content_type_category="pdf",
            is_supported_type=True,
            oversized=False,
        )
    ]
    thread_info = {
        "thread_id": None,
        "parent_message_id": None,
        "latest_message_id": None,
        "message_ids": [],
    }

    email = normalize_email(
        parsed_email=parsed,
        headers=headers,
        bodies=bodies,
        attachments=attachments,
        thread_info=thread_info,
        account_id="acct123",
        mailbox="INBOX",
        uid="2",
        uid_validity=None,
        is_read=True,
    )

    assert email.has_attachments is True
    assert len(email.attachments) == 1
    assert email.attachments[0].filename == "report.pdf"
    assert email.is_read is True
    assert email.uid_validity is None


def test_normalize_email_processing_error():
    parsed = _parsed_email([])
    headers = {
        "sender_name": None,
        "sender_email": None,
        "to_recipients": [],
        "cc_recipients": [],
        "bcc_recipients": [],
        "subject": None,
        "message_id": None,
        "in_reply_to": None,
        "references": [],
        "reply_to": None,
        "sent_at": None,
        "received_at": None,
    }
    bodies = _bodies()
    thread_info = {
        "thread_id": None,
        "parent_message_id": None,
        "latest_message_id": None,
        "message_ids": [],
    }

    email = normalize_email(
        parsed_email=parsed,
        headers=headers,
        bodies=bodies,
        attachments=[],
        thread_info=thread_info,
        account_id="acct123",
        mailbox="INBOX",
        uid="3",
        uid_validity=None,
        is_read=False,
        processing_status="failed",
        processing_error="boom",
    )

    assert email.processing_status == "failed"
    assert email.processing_error == "boom"
