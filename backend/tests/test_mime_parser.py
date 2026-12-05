"""Tests for the MIME parser (Module 3).

All tests use synthetic email fixtures. No network, no real credentials,
and no live email providers are used.
"""

import pytest

from app.services.email_processing.mime_parser import (
    EmailPart,
    ParsedEmail,
    parse_email,
)


# ---------------------------------------------------------------------------
# Synthetic fixtures
# ---------------------------------------------------------------------------

PLAIN_TEXT_EMAIL = b"""From: "Alice" <alice@example.com>
To: Bob <bob@example.com>, carol@example.com
Subject: Hello World
Date: Mon, 01 Jan 2024 00:00:00 +0000
Message-ID: <abc123@example.com>

This is the plain-text body.
"""

HTML_EMAIL = b"""From: sender@example.com
To: recipient@example.com
Subject: HTML email
Content-Type: text/html

<html><body><p>Hello <b>world</b></p></body></html>
"""

MULTIPART_ALTERNATIVE = b"""From: sender@example.com
To: recipient@example.com
Subject: Multipart alternative
Content-Type: multipart/alternative; boundary="boundary123"

--boundary123
Content-Type: text/plain; charset="utf-8"

This is the plain text part.

--boundary123
Content-Type: text/html; charset="utf-8"

<html><body><p>This is the <b>HTML</b> part.</p></body></html>

--boundary123--
"""

ENCODED_HEADERS_EMAIL = b"""From: =?UTF-8?B?QWxpY2U=?= <alice@example.com>
Subject: =?UTF-8?B?SGVsbG8gd29ybGQ=?=
To: recipient@example.com

Body text.
"""

NON_ENGLISH_EMAIL = (
    b"From: sender@example.com\n"
    b"To: recipient@example.com\n"
    b"Subject: =?UTF-8?B?5L2g5aW977yM?=\n"
    b'Content-Type: text/plain; charset="utf-8"\n'
    b"\n"
    b"Hello, \xe4\xb8\x96\xe7\x95\x8c\n"
)

MISSING_HEADERS_EMAIL = b"""Content-Type: text/plain

Just a body, no headers.
"""

MALFORMED_MIME_EMAIL = b"""From: sender@example.com
Content-Type: multipart/mixed; boundary="broken

--boundary
Content-Type: text/plain

body
--boundary
"""

EMPTY_BODY_EMAIL = b"""From: sender@example.com
To: recipient@example.com
Subject: Empty body
Content-Type: text/plain

"""


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_plain_text_email():
    result = parse_email(PLAIN_TEXT_EMAIL)
    assert isinstance(result, ParsedEmail)
    assert result.is_multipart is False
    assert result.content_type == "text/plain"
    assert result.size > 0
    assert len(result.parse_warnings) == 0
    # Body part present.
    assert len(result.parts) == 1
    assert result.parts[0].mime_type == "text/plain"
    assert b"plain-text body" in result.parts[0].payload


def test_html_email():
    result = parse_email(HTML_EMAIL)
    assert result.content_type == "text/html"
    assert result.is_multipart is False
    assert b"Hello" in result.parts[0].payload


def test_multipart_alternative():
    result = parse_email(MULTIPART_ALTERNATIVE)
    assert result.is_multipart is True
    assert result.content_type == "multipart/alternative"
    # Two non-multipart parts (text/plain and text/html).
    leaf_parts = [p for p in result.parts if p.mime_type != "multipart"]
    assert len(leaf_parts) == 2
    mime_types = {p.mime_type for p in leaf_parts}
    assert mime_types == {"text/plain", "text/html"}


def test_encoded_headers():
    result = parse_email(ENCODED_HEADERS_EMAIL)
    assert result.parse_warnings == []
    # Parsed successfully without crashing on encoded headers.
    assert result.message is not None


def test_non_english_content():
    result = parse_email(NON_ENGLISH_EMAIL)
    assert result.parse_warnings == []
    assert result.parts[0].payload is not None


def test_missing_headers():
    result = parse_email(MISSING_HEADERS_EMAIL)
    assert result.parse_warnings == []
    assert result.content_type == "text/plain"


def test_malformed_mime_does_not_crash():
    # Should not raise; records a warning instead.
    result = parse_email(MALFORMED_MIME_EMAIL)
    assert isinstance(result, ParsedEmail)
    assert result.message is not None


def test_empty_body():
    result = parse_email(EMPTY_BODY_EMAIL)
    assert result.parse_warnings == []
    assert result.parts[0].payload == b"" or result.parts[0].payload is None


def test_unknown_charset_does_not_crash():
    email_with_unknown_charset = b"""From: a@b.com
Content-Type: text/plain; charset="unknown-charset-xyz"

body
"""
    result = parse_email(email_with_unknown_charset)
    assert isinstance(result, ParsedEmail)
    assert result.message is not None


def test_email_part_fields():
    part = EmailPart(
        part_id="part-0",
        mime_type="text/plain",
        content_disposition="inline",
        filename=None,
        payload=b"hi",
        charset="utf-8",
        content_id=None,
        size=2,
    )
    assert part.mime_type == "text/plain"
    assert part.size == 2


def test_email_part_attachment():
    part = EmailPart(
        part_id="part-1",
        mime_type="application/pdf",
        content_disposition="attachment",
        filename="report.pdf",
        payload=b"%PDF",
        charset=None,
        content_id=None,
        size=4,
    )
    assert part.filename == "report.pdf"
    assert part.content_disposition == "attachment"


def test_parse_email_returns_consistent_structure():
    result = parse_email(PLAIN_TEXT_EMAIL)
    assert hasattr(result, "raw_bytes")
    assert hasattr(result, "message")
    assert hasattr(result, "is_multipart")
    assert hasattr(result, "content_type")
    assert hasattr(result, "charset")
    assert hasattr(result, "parts")
    assert hasattr(result, "parse_warnings")
    assert isinstance(result.parse_warnings, list)
