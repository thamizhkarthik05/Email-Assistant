"""MIME email parser for MailMind AI.

Parses raw RFC 822 / MIME message bytes into a structured result using
Python's standard-library ``email`` package. Designed to never crash on
malformed MIME: every parsing step is wrapped, and unsafe fallbacks are
used when decoding fails.

Emails are untrusted input. This parser performs no script execution,
no external resource loading, and no HTML rendering. It only extracts
structure and text.
"""

import logging
from email import policy
from email.header import decode_header, make_header
from email.message import Message
from email.utils import getaddresses, parsedate_to_datetime
from typing import Any, List, Optional

logger = logging.getLogger("mailmind.email.mime_parser")


class EmailPart:
    """A single MIME part within a message."""

    def __init__(
        self,
        *,
        part_id: str,
        mime_type: str,
        content_disposition: str,
        filename: Optional[str],
        payload: Optional[bytes],
        charset: Optional[str],
        content_id: Optional[str],
        size: int,
    ) -> None:
        self.part_id = part_id
        self.mime_type = mime_type
        self.content_disposition = content_disposition  # attachment / inline / ...
        self.filename = filename
        self.payload = payload  # decoded bytes (may be None for multipart containers)
        self.charset = charset
        self.content_id = content_id
        self.size = size


class ParsedEmail:
    """Result of parsing a raw MIME message."""

    def __init__(
        self,
        *,
        raw_bytes: bytes,
        message: Message,
        is_multipart: bool,
        content_type: str,
        charset: Optional[str],
        parts: List[EmailPart],
        parse_warnings: List[str],
    ) -> None:
        self.raw_bytes = raw_bytes
        self.message = message
        self.is_multipart = is_multipart
        self.content_type = content_type
        self.charset = charset
        self.parts = parts
        self.parse_warnings = parse_warnings

    @property
    def size(self) -> int:
        return len(self.raw_bytes)


def _decode_header_value(value: Optional[str]) -> Optional[str]:
    """Decode an RFC 2047 encoded header value to a Unicode string.

    Returns ``None`` for empty/missing input. On decode failure returns
    the raw value (best effort) and logs a warning.
    """
    if not value:
        return None
    try:
        decoded = make_header(decode_header(value))
        return str(decoded)
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Failed to decode header value %r: %s", value, exc)
        return value


def _get_first_payload_part(message: Message) -> Any:
    """Return the first non-multipart part's payload generator, else None."""
    if message.is_multipart():
        for part in message.walk():
            if not part.is_multipart():
                return part
        return None
    return message


def _sanitize_filename(filename: Optional[str]) -> Optional[str]:
    """Best-effort filename sanitization. Removes path separators.

    Does not fully neutralize dangerous names; callers should apply
    additional validation before any disk storage.
    """
    if not filename:
        return None
    # Decode RFC 2047 encoded filename first.
    decoded = _decode_header_value(filename) or filename
    # Strip directory components.
    basename = decoded.replace("\\", "/").split("/")[-1]
    # Remove leading dots and control characters.
    basename = "".join(ch for ch in basename if ord(ch) >= 32)
    basename = basename.lstrip(".")
    return basename or None


def parse_email(raw_bytes: bytes) -> ParsedEmail:
    """Parse raw MIME message bytes into a :class:`ParsedEmail`.

    Never raises on malformed input; wraps every step and records
    warnings instead.
    """
    parse_warnings: List[str] = []

    # 1. Parse the raw bytes into a Message object.
    try:
        message = email_message_from_bytes(raw_bytes)
    except Exception as exc:
        logger.warning("MIME parse failed: %s", exc)
        parse_warnings.append(f"parse_failed: {exc}")
        # Construct a minimal empty message so downstream code still works.
        message = email_message_from_bytes(b"")
        return ParsedEmail(
            raw_bytes=raw_bytes,
            message=message,
            is_multipart=False,
            content_type="text/plain",
            charset=None,
            parts=[],
            parse_warnings=parse_warnings,
        )

    is_multipart = message.is_multipart()
    content_type = message.get_content_type() or "text/plain"
    charset = message.get_charset()

    # 2. Walk parts and extract metadata.
    parts: List[EmailPart] = []
    part_index = 0
    try:
        iterator = message.walk() if is_multipart else [message]
        for part in iterator:
            if is_multipart and part.is_multipart():
                # Skip multipart container parts themselves.
                continue

            part_id = f"part-{part_index}"
            part_index += 1

            mime_type = part.get_content_type() or "application/octet-stream"
            content_disposition = str(part.get_content_disposition() or "inline")
            filename = _sanitize_filename(part.get_filename())
            content_id = part.get("Content-ID")
            if content_id:
                content_id = content_id.strip("<>")

            # Decode payload safely.
            payload: Optional[bytes] = None
            try:
                payload = part.get_payload(decode=True)
            except Exception as exc:
                logger.warning("Failed to decode part payload: %s", exc)
                parse_warnings.append(f"payload_decode_failed: {exc}")
                payload = None

            part_charset = part.get_charset()
            part_charset_str = str(part_charset) if part_charset else None

            size = len(payload) if payload else 0

            parts.append(
                EmailPart(
                    part_id=part_id,
                    mime_type=mime_type,
                    content_disposition=content_disposition,
                    filename=filename,
                    payload=payload,
                    charset=part_charset_str,
                    content_id=content_id,
                    size=size,
                )
            )
    except Exception as exc:
        logger.warning("MIME part walk failed: %s", exc)
        parse_warnings.append(f"part_walk_failed: {exc}")

    return ParsedEmail(
        raw_bytes=raw_bytes,
        message=message,
        is_multipart=is_multipart,
        content_type=content_type,
        charset=str(charset) if charset else None,
        parts=parts,
        parse_warnings=parse_warnings,
    )


# ---------------------------------------------------------------------------
# Backward-compatible wrapper so this module works whether or not the
# installed ``email`` package exposes ``message_from_bytes`` at top level.
# ---------------------------------------------------------------------------
def email_message_from_bytes(raw_bytes: bytes) -> Message:
    """Parse bytes into an ``email.message.Message`` (policy.default)."""
    from email import message_from_bytes

    return message_from_bytes(raw_bytes, policy=policy.default)
