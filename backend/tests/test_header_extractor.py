"""Tests for the header extractor (Module 3).

All tests use synthetic email.message objects built from string
fixtures. No network, no real credentials, no live providers.
"""

from email.message import Message
from email import message_from_string

import pytest

from app.services.email_processing.header_extractor import (
    extract_all_headers,
    extract_date,
    extract_from,
    extract_in_reply_to,
    extract_message_id,
    extract_recipients,
    extract_references,
    extract_sender,
    extract_subject,
)


def _msg(text: str) -> Message:
    return message_from_string(text)


# ---------------------------------------------------------------------------
# From
# ---------------------------------------------------------------------------


def test_extract_from_with_name_and_email():
    msg = _msg('From: "Alice Smith" <alice@example.com>')
    name, email = extract_from(msg)
    assert name == "Alice Smith"
    assert email == "alice@example.com"


def test_extract_from_email_only():
    msg = _msg("From: alice@example.com")
    name, email = extract_from(msg)
    assert name is None
    assert email == "alice@example.com"


def test_extract_from_missing():
    msg = _msg("Subject: Hi\n\nbody")
    name, email = extract_from(msg)
    assert name is None
    assert email is None


def test_extract_from_encoded_display_name():
    msg = _msg('From: =?UTF-8?B?QWxpY2U=?= <alice@example.com>')
    name, email = extract_from(msg)
    assert email == "alice@example.com"


# ---------------------------------------------------------------------------
# Sender
# ---------------------------------------------------------------------------


def test_extract_sender_present():
    msg = _msg("Sender: sender@example.com\n\nbody")
    name, email = extract_sender(msg)
    assert email == "sender@example.com"


def test_extract_sender_absent():
    msg = _msg("From: a@b.com\n\nbody")
    assert extract_sender(msg) == (None, None)


# ---------------------------------------------------------------------------
# Recipients
# ---------------------------------------------------------------------------


def test_extract_recipients_multiple():
    msg = _msg("To: Bob <bob@example.com>, carol@example.com, \"Dan\" <dan@example.com>")
    recipients = extract_recipients(msg, "To")
    assert len(recipients) == 3
    assert recipients[0].email_address == "bob@example.com"
    assert recipients[0].display_name == "Bob"
    assert recipients[0].recipient_type == "to"
    assert recipients[1].email_address == "carol@example.com"
    assert recipients[1].display_name is None
    assert recipients[2].display_name == "Dan"


def test_extract_recipients_cc():
    msg = _msg("Cc: cc1@example.com, cc2@example.com")
    recipients = extract_recipients(msg, "Cc")
    assert len(recipients) == 2
    assert all(r.recipient_type == "cc" for r in recipients)


def test_extract_recipients_bcc():
    msg = _msg("Bcc: bcc1@example.com")
    recipients = extract_recipients(msg, "Bcc")
    assert len(recipients) == 1
    assert recipients[0].recipient_type == "bcc"


def test_extract_recipients_missing():
    msg = _msg("From: a@b.com\n\nbody")
    assert extract_recipients(msg, "To") == []


# ---------------------------------------------------------------------------
# Subject
# ---------------------------------------------------------------------------


def test_extract_subject():
    msg = _msg("Subject: Hello World\n\nbody")
    assert extract_subject(msg) == "Hello World"


def test_extract_subject_missing():
    msg = _msg("From: a@b.com\n\nbody")
    assert extract_subject(msg) is None


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------


def test_extract_date_valid():
    msg = _msg("Date: Mon, 01 Jan 2024 00:00:00 +0000\n\nbody")
    dt = extract_date(msg)
    assert dt is not None
    assert dt.year == 2024
    assert dt.month == 1
    assert dt.day == 1


def test_extract_date_invalid():
    msg = _msg("Date: not-a-date\n\nbody")
    assert extract_date(msg) is None


def test_extract_date_missing():
    msg = _msg("From: a@b.com\n\nbody")
    assert extract_date(msg) is None


# ---------------------------------------------------------------------------
# Message-ID / threading headers
# ---------------------------------------------------------------------------


def test_extract_message_id():
    msg = _msg("Message-ID: <abc123@example.com>\n\nbody")
    assert extract_message_id(msg) == "abc123@example.com"


def test_extract_message_id_missing():
    msg = _msg("Subject: Hi\n\nbody")
    assert extract_message_id(msg) is None


def test_extract_in_reply_to():
    msg = _msg("In-Reply-To: <prev@example.com>\n\nbody")
    assert extract_in_reply_to(msg) == "prev@example.com"


def test_extract_references():
    msg = _msg("References: <a@example.com> <b@example.com>\n\nbody")
    refs = extract_references(msg)
    assert refs == ["a@example.com", "b@example.com"]


def test_extract_references_missing():
    msg = _msg("Subject: Hi\n\nbody")
    assert extract_references(msg) == []


# ---------------------------------------------------------------------------
# Reply-To / Return-Path
# ---------------------------------------------------------------------------


def test_extract_reply_to():
    msg = _msg("Reply-To: reply@example.com\n\nbody")
    assert extract_all_headers(msg)["reply_to"] == "reply@example.com"


def test_extract_return_path():
    msg = _msg("Return-Path: bounce@example.com\n\nbody")
    assert extract_all_headers(msg)["return_path"] == "bounce@example.com"


# ---------------------------------------------------------------------------
# All headers
# ---------------------------------------------------------------------------


def test_extract_all_headers():
    msg = _msg(
        'From: "Alice" <alice@example.com>\n'
        "To: Bob <bob@example.com>\n"
        "Cc: carol@example.com\n"
        "Subject: Hi\n"
        "Date: Mon, 01 Jan 2024 00:00:00 +0000\n"
        "Message-ID: <m1@example.com>\n"
        "In-Reply-To: <m0@example.com>\n"
        "References: <m0@example.com>\n"
        "Reply-To: reply@example.com\n"
        "\n"
        "body\n"
    )
    headers = extract_all_headers(msg)
    assert headers["sender_name"] == "Alice"
    assert headers["sender_email"] == "alice@example.com"
    assert headers["subject"] == "Hi"
    assert headers["message_id"] == "m1@example.com"
    assert headers["in_reply_to"] == "m0@example.com"
    assert headers["references"] == ["m0@example.com"]
    assert headers["reply_to"] == "reply@example.com"
    assert headers["sent_at"] is not None
    assert len(headers["to_recipients"]) == 1
    assert headers["to_recipients"][0].email_address == "bob@example.com"
    assert len(headers["cc_recipients"]) == 1
    assert headers["cc_recipients"][0].email_address == "carol@example.com"
