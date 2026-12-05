"""Tests for body extraction (Module 4).

All tests use synthetic ``ParsedEmail`` fixtures. No network, no real
credentials, no live providers.
"""

import pytest

from app.services.email_processing.body_extractor import (
    ExtractedBodies,
    extract_bodies,
)
from app.services.email_processing.mime_parser import (
    EmailPart,
    ParsedEmail,
)


def _part(mime_type: str, payload: bytes, disposition: str = "inline",
          filename: str | None = None, charset: str | None = "utf-8") -> EmailPart:
    return EmailPart(
        part_id="part-0",
        mime_type=mime_type,
        content_disposition=disposition,
        filename=filename,
        payload=payload,
        charset=charset,
        content_id=None,
        size=len(payload),
    )


def _parsed_email(parts) -> ParsedEmail:
    return ParsedEmail(
        raw_bytes=b"",
        message=None,  # type: ignore[arg-type]
        is_multipart=len(parts) > 1,
        content_type="multipart/mixed",
        charset="utf-8",
        parts=parts,
        parse_warnings=[],
    )


def test_plain_text_body_only():
    parsed = _parsed_email([_part("text/plain", b"Hello body")])
    result = extract_bodies(parsed)
    assert result.text_body == "Hello body"
    assert result.html_body is None
    assert result.normalized_text_body == "Hello body"
    assert result.body_content_type == "text/plain"


def test_html_body_only_derives_text():
    parsed = _parsed_email([_part("text/html", b"<p>Hello <b>world</b></p>")])
    result = extract_bodies(parsed)
    assert result.html_body is not None
    assert "Hello" in result.html_body
    assert result.text_body is None
    assert "Hello" in result.normalized_text_body
    assert "world" in result.normalized_text_body
    assert result.body_content_type == "text/html"


def test_multipart_prefers_plain_text():
    parsed = _parsed_email([
        _part("text/plain", b"Plain text version"),
        _part("text/html", b"<p>HTML version</p>"),
    ])
    result = extract_bodies(parsed)
    assert result.text_body == "Plain text version"
    assert result.html_body is not None
    assert result.normalized_text_body == "Plain text version"
    assert result.body_content_type == "text/plain"


def test_no_parts():
    parsed = _parsed_email([])
    result = extract_bodies(parsed)
    assert result.text_body is None
    assert result.html_body is None
    assert result.normalized_text_body is None


def test_empty_body():
    parsed = _parsed_email([_part("text/plain", b"")])
    result = extract_bodies(parsed)
    assert result.text_body == ""
    assert result.normalized_text_body == ""


def test_extracted_bodies_fields():
    bodies = ExtractedBodies(
        text_body="hi",
        html_body=None,
        normalized_text_body="hi",
        body_content_type="text/plain",
    )
    assert bodies.text_body == "hi"
    assert bodies.body_content_type == "text/plain"


def test_html_with_script_is_sanitized_in_normalized():
    parsed = _parsed_email([
        _part("text/html", b"<p>Safe</p><script>bad()</script>")
    ])
    result = extract_bodies(parsed)
    assert "bad" not in result.normalized_text_body
    assert "Safe" in result.normalized_text_body
