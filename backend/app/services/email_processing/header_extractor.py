"""Header extraction and normalization for MailMind AI.

Extracts and normalizes RFC 5322 headers from a parsed MIME message:

- From, To, Cc, Bcc (when available)
- Subject, Date, Message-ID, In-Reply-To, References, Reply-To, Sender, Return-Path

Uses Python's standard-library ``email.header`` (RFC 2047 decoding) and
``email.utils`` (address parsing, date parsing). Missing or malformed
headers are handled safely; nothing is invented.
"""

import logging
from datetime import datetime, timezone
from email.message import Message
from email.utils import getaddresses, parsedate_to_datetime
from typing import List, Optional, Tuple

from app.schemas.processed_email import EmailRecipient

logger = logging.getLogger("mailmind.email.header_extractor")


def _decode(value: Optional[str]) -> Optional[str]:
    """Decode an RFC 2047 header value, returning ``None`` if absent."""
    if not value:
        return None
    try:
        from email.header import decode_header, make_header

        return str(make_header(decode_header(value)))
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Header decode failed for %r: %s", value, exc)
        return value


def _normalize_whitespace(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return " ".join(value.split())


def extract_from(message: Message) -> Tuple[Optional[str], Optional[str]]:
    """Return (sender_name, sender_email) from the From header.

    Never confuses the display name with the email address.
    """
    raw = message.get("From")
    if not raw:
        return None, None
    decoded = _decode(raw) or ""
    pairs = getaddresses([decoded])
    if not pairs:
        return _normalize_whitespace(decoded), None
    name, addr = pairs[0]
    name = _normalize_whitespace(name) or None
    addr = addr.lower() if addr else None
    return name, addr


def extract_sender(message: Message) -> Tuple[Optional[str], Optional[str]]:
    """Return (sender_name, sender_email) from the Sender header, if present."""
    raw = message.get("Sender")
    if not raw:
        return None, None
    decoded = _decode(raw) or ""
    pairs = getaddresses([decoded])
    if not pairs:
        return _normalize_whitespace(decoded), None
    name, addr = pairs[0]
    return _normalize_whitespace(name) or None, (addr.lower() if addr else None)


def extract_recipients(message: Message, header_name: str) -> List[EmailRecipient]:
    """Return a list of recipients for the given header (To / Cc / Bcc).

    Supports multiple recipients and missing headers.
    """
    raw = message.get(header_name)
    if not raw:
        return []
    decoded = _decode(raw) or ""
    pairs = getaddresses([decoded])
    recipients: List[EmailRecipient] = []
    header_key = header_name.lower()
    for name, addr in pairs:
        # Ensure email_address is always a string — guard against
        # getaddresses() returning a tuple in certain header formats.
        addr_str = addr if isinstance(addr, str) else None
        recipients.append(
            EmailRecipient(
                display_name=_normalize_whitespace(name) or None,
                email_address=(addr_str.lower() if addr_str else None),
                recipient_type=header_key,
            )
        )
    return recipients


def extract_reply_to(message: Message) -> Optional[str]:
    """Return the Reply-To value, decoded."""
    raw = message.get("Reply-To")
    if not raw:
        return None
    return _normalize_whitespace(_decode(raw))


def extract_return_path(message: Message) -> Optional[str]:
    """Return the Return-Path value, if present."""
    raw = message.get("Return-Path")
    if not raw:
        return None
    return _normalize_whitespace(_decode(raw))


def extract_subject(message: Message) -> Optional[str]:
    """Return the decoded Subject, or None if absent."""
    raw = message.get("Subject")
    if not raw:
        return None
    return _normalize_whitespace(_decode(raw))


def extract_message_id(message: Message) -> Optional[str]:
    """Return the Message-ID, stripped of angle brackets."""
    raw = message.get("Message-ID")
    if not raw:
        return None
    value = _decode(raw) or ""
    return value.strip().strip("<>") or None


def extract_in_reply_to(message: Message) -> Optional[str]:
    """Return the In-Reply-To value, stripped of angle brackets."""
    raw = message.get("In-Reply-To")
    if not raw:
        return None
    value = _decode(raw) or ""
    return value.strip().strip("<>") or None


def extract_references(message: Message) -> List[str]:
    """Return the list of Message-IDs from the References header."""
    raw = message.get("References")
    if not raw:
        return []
    decoded = _decode(raw) or ""
    # References is a whitespace-separated list of msg-ids.
    ids: List[str] = []
    for token in decoded.split():
        token = token.strip("<>")
        if token:
            ids.append(token)
    return ids


def extract_date(message: Message) -> Optional[datetime]:
    """Return the Date header parsed to a timezone-aware UTC datetime.

    Returns None if the header is missing or unparseable.
    """
    raw = message.get("Date")
    if not raw:
        return None
    decoded = _decode(raw)
    if not decoded:
        return None
    try:
        dt = parsedate_to_datetime(decoded)
    except (TypeError, ValueError) as exc:
        logger.warning("Failed to parse date %r: %s", decoded, exc)
        return None
    if dt is None:
        return None
    # Normalize to UTC.
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt


def extract_all_headers(message: Message) -> dict:
    """Convenience: extract every supported header into a dict.

    Useful for assembling a normalized email record.
    """
    sender_name, sender_email = extract_from(message)
    return {
        "sender_name": sender_name,
        "sender_email": sender_email,
        "to_recipients": extract_recipients(message, "To"),
        "cc_recipients": extract_recipients(message, "Cc"),
        "bcc_recipients": extract_recipients(message, "Bcc"),
        "reply_to": extract_reply_to(message),
        "return_path": extract_return_path(message),
        "subject": extract_subject(message),
        "message_id": extract_message_id(message),
        "in_reply_to": extract_in_reply_to(message),
        "references": extract_references(message),
        "sent_at": extract_date(message),
    }
