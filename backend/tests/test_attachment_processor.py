"""Tests for attachment metadata extraction (Module 5).

All tests use synthetic ``ParsedEmail`` fixtures. No attachment binaries
are written to disk, no scripts execute, and no live providers are used.
"""

import pytest

from app.services.email_processing.attachment_processor import (
    AttachmentInfo,
    DEFAULT_MAX_ATTACHMENT_SIZE,
    extract_attachments,
    is_attachment_safe_to_store,
)
from app.services.email_processing.mime_parser import (
    EmailPart,
    ParsedEmail,
)


def _part(
    mime_type: str,
    disposition: str,
    payload: bytes,
    filename: str | None = None,
    content_id: str | None = None,
    charset: str | None = "utf-8",
) -> EmailPart:
    return EmailPart(
        part_id=f"part-{len(payload)}",
        mime_type=mime_type,
        content_disposition=disposition,
        filename=filename,
        payload=payload,
        charset=charset,
        content_id=content_id,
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


def test_pdf_attachment_metadata():
    parsed = _parsed_email([
        _part("application/pdf", "attachment", b"%PDF-1.4 fake", filename="report.pdf"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    att = attachments[0]
    assert att.filename == "report.pdf"
    assert att.content_type == "application/pdf"
    assert att.disposition == "attachment"
    assert att.size_bytes == 13  # len(b"%PDF-1.4 fake")
    assert att.is_inline is False
    assert att.content_type_category == "pdf"
    assert att.is_supported_type is True
    assert att.oversized is False


def test_image_attachment_metadata():
    parsed = _parsed_email([
        _part("image/png", "attachment", b"\x89PNG fake", filename="screenshot.png"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    att = attachments[0]
    assert att.filename == "screenshot.png"
    assert att.content_type_category == "image"
    assert att.is_supported_type is True


def test_encoded_filename():
    # mime_parser already decodes RFC 2047 filenames; here we pass a
    # pre-decoded name with a path separator to test sanitization.
    parsed = _parsed_email([
        _part("text/plain", "attachment", b"data", filename="../../evil.txt"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    assert attachments[0].filename == "evil.txt"
    assert attachments[0].filename != "../../evil.txt"


def test_missing_filename():
    parsed = _parsed_email([
        _part("application/octet-stream", "attachment", b"data", filename=None),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    assert attachments[0].filename == "unnamed-attachment"


def test_malformed_attachment_does_not_crash():
    parsed = _parsed_email([
        _part("text/plain", "attachment", b"", filename=""),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1


def test_oversized_attachment():
    big = b"x" * (DEFAULT_MAX_ATTACHMENT_SIZE + 1)
    parsed = _parsed_email([
        _part("application/zip", "attachment", big, filename="large.zip"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    assert attachments[0].oversized is True
    assert is_attachment_safe_to_store(attachments[0]) is False


def test_inline_attachment():
    parsed = _parsed_email([
        _part("image/png", "inline", b"\x89PNG", filename="logo.png", content_id="img1"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    att = attachments[0]
    assert att.is_inline is True
    assert att.content_id == "img1"
    assert att.disposition == "inline"

def test_path_traversal_filename_rejected():
    parsed = _parsed_email([
        _part("text/plain", "attachment", b"data", filename="../../../etc/passwd"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    assert attachments[0].filename == "passwd"
    assert is_attachment_safe_to_store(attachments[0]) is False


def test_unsupported_type():
    parsed = _parsed_email([
        _part("application/x-msdownload", "attachment", b"MZ fake", filename="program.exe"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 1
    assert attachments[0].is_supported_type is False


def test_no_attachments():
    parsed = _parsed_email([
        _part("text/plain", "inline", b"just body"),
    ])
    attachments = extract_attachments(parsed)
    assert attachments == []


def test_multiple_attachments_ordering():
    parsed = _parsed_email([
        _part("text/plain", "inline", b"body"),
        _part("application/pdf", "attachment", b"%PDF", filename="a.pdf"),
        _part("image/png", "attachment", b"\x89PNG", filename="b.png"),
    ])
    attachments = extract_attachments(parsed)
    assert len(attachments) == 2
    assert attachments[0].filename == "a.pdf"
    assert attachments[0].position == 1
    assert attachments[1].filename == "b.png"
    assert attachments[1].position == 2


def test_attachment_info_fields():
    info = AttachmentInfo(
        filename="x.txt",
        content_type="text/plain",
        disposition="attachment",
        size_bytes=5,
        content_id=None,
        is_inline=False,
        position=1,
        content_type_category="txt",
        is_supported_type=True,
        oversized=False,
    )
    assert info.filename == "x.txt"
    assert info.oversized is False
