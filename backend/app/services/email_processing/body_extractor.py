"""Email body extraction for MailMind AI.

Extracts plain-text and HTML bodies from a parsed MIME message and
produces a normalized, safe text rendering. Prefers plain-text when
available; otherwise derives text from HTML (scripts/styles stripped).

Emails are untrusted input. No active content is executed.
"""

import logging
from typing import List, Optional

from app.services.email_processing.html_processor import html_to_text
from app.services.email_processing.mime_parser import EmailPart, ParsedEmail

logger = logging.getLogger("mailmind.email.body_extractor")


class ExtractedBodies:
    """Result of body extraction."""

    def __init__(
        self,
        *,
        text_body: Optional[str],
        html_body: Optional[str],
        normalized_text_body: Optional[str],
        body_content_type: Optional[str],
    ) -> None:
        self.text_body = text_body
        self.html_body = html_body
        self.normalized_text_body = normalized_text_body
        self.body_content_type = body_content_type


def _decode_payload(part: EmailPart) -> Optional[str]:
    """Decode an EmailPart payload to a Unicode string using its charset."""
    if part.payload is None:
        return None
    charset = part.charset or "utf-8"
    try:
        return part.payload.decode(charset, errors="replace").strip()
    except (LookupError, UnicodeDecodeError):
        # Unknown or invalid charset: fall back to utf-8 with replacement.
        logger.warning("Failed to decode part with charset %r; using utf-8", charset)
        try:
            return part.payload.decode("utf-8", errors="replace").strip()
        except Exception:  # pragma: no cover - defensive
            return None


def _find_parts_by_mime(parts: List[EmailPart], mime_type: str) -> List[EmailPart]:
    """Return parts whose mime type matches (case-insensitive subtype)."""
    target = mime_type.lower()
    matches: List[EmailPart] = []
    for part in parts:
        part_type = part.mime_type.lower()
        if part_type == target or part_type == f"text/{target.split('/')[-1]}":
            matches.append(part)
    return matches


def extract_bodies(parsed_email: ParsedEmail) -> ExtractedBodies:
    """Extract bodies from a parsed MIME message.

    Rules:
    - Prefer a usable plain-text alternative when available.
    - Preserve HTML content separately.
    - Convert HTML to readable text (scripts/styles stripped).
    - body_content_type reflects the chosen primary body type.
    """
    parts = parsed_email.parts
    text_parts = _find_parts_by_mime(parts, "text/plain")
    html_parts = _find_parts_by_mime(parts, "text/html")

    text_body: Optional[str] = None
    html_body: Optional[str] = None

    # Extract both body types independently.
    if text_parts:
        text_body = _decode_payload(text_parts[0])
    if html_parts:
        html_body = _decode_payload(html_parts[0])

    # Determine primary body content type: plain text preferred.
    if text_parts:
        body_content_type = "text/plain"
    elif html_parts:
        body_content_type = "text/html"
    else:
        # Fall back to the first part regardless of type.
        if parts:
            text_body = _decode_payload(parts[0]) if text_body is None else text_body
            body_content_type = parsed_email.content_type or "text/plain"
        else:
            body_content_type = None

    # Normalized text: use plain text if available, else derive from HTML.
    normalized_text_body: Optional[str] = None
    if text_body is not None:
        normalized_text_body = text_body
    elif html_body is not None:
        normalized_text_body = html_to_text(html_body)

    return ExtractedBodies(
        text_body=text_body,
        html_body=html_body,
        normalized_text_body=normalized_text_body,
        body_content_type=body_content_type,
    )
