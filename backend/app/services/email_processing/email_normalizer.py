"""Email normalization for MailMind AI.

Assembles a normalized :class:`app.schemas.processed_email.ProcessedEmail`
Pydantic model from parsed MIME data, extracted headers, bodies,
attachments, and thread relationships.

No AI-generated fields are introduced in this phase.
"""

import logging
from typing import Any, Dict, List, Optional

from app.services.email_processing.mime_parser import ParsedEmail
from app.schemas.processed_email import (
    EmailAttachment,
    EmailRecipient,
    ProcessedEmail,
)
from app.services.email_processing.attachment_processor import AttachmentInfo
from app.services.email_processing.thread_processor import (
    extract_thread_relationships,
)

logger = logging.getLogger("mailmind.email.normalizer")


def _recipients_to_schema(recipients: List[EmailRecipient]) -> List[EmailRecipient]:
    """Pass-through; ensures we work with the schema type."""
    return recipients


def _attachments_to_schema(infos: List[AttachmentInfo]) -> List[EmailAttachment]:
    """Convert AttachmentInfo objects to Pydantic EmailAttachment schemas."""
    return [
        EmailAttachment(
            filename=info.filename,
            content_type=info.content_type,
            disposition=info.disposition,
            size_bytes=info.size_bytes,
            content_id=info.content_id,
            is_inline=info.is_inline,
        )
        for info in infos
    ]


def normalize_email(
    *,
    parsed_email: ParsedEmail,
    headers: Dict[str, Any],
    bodies,
    attachments: List[AttachmentInfo],
    thread_info: Dict[str, Any],
    account_id: str,
    mailbox: str,
    uid: str,
    uid_validity: Optional[str],
    is_read: bool,
    processing_status: str = "processed",
    processing_error: Optional[str] = None,
) -> ProcessedEmail:
    """Assemble a :class:`ProcessedEmail` from processing pipeline outputs.

    Parameters
    ----------
    parsed_email:
        Result of MIME parsing (used only for size/content-type hints).
    bodies:
        :class:`ExtractedBodies` from body extraction.
    attachments:
        List of :class:`AttachmentInfo` from attachment extraction.
    thread_info:
        Dict from :func:`thread_processor.extract_thread_relationships`.
    account_id:
        Stable account identifier (hash).
    mailbox:
        Mailbox folder name.
    uid:
        IMAP unique identifier.
    uid_validity:
        IMAP UIDVALIDITY for the mailbox session.
    is_read:
        IMAP \\Seen flag.
    processing_status:
        Pipeline status string.
    processing_error:
        Error message if processing failed.
    """
    sender_name = headers.get("sender_name")
    sender_email = headers.get("sender_email")

    return ProcessedEmail(
        account_id=account_id,
        mailbox=mailbox,
        uid=uid,
        uid_validity=uid_validity,
        message_id=headers.get("message_id"),
        in_reply_to=headers.get("in_reply_to"),
        references=headers.get("references"),
        subject=headers.get("subject"),
        sender_name=sender_name,
        sender_email=sender_email,
        to_recipients=_recipients_to_schema(headers.get("to_recipients", [])),
        cc_recipients=_recipients_to_schema(headers.get("cc_recipients", [])),
        bcc_recipients=_recipients_to_schema(headers.get("bcc_recipients", [])),
        reply_to=headers.get("reply_to"),
        received_at=headers.get("received_at"),
        sent_at=headers.get("sent_at"),
        text_body=bodies.text_body if bodies else None,
        html_body=bodies.html_body if bodies else None,
        normalized_text_body=bodies.normalized_text_body if bodies else None,
        body_content_type=bodies.body_content_type if bodies else None,
        is_read=is_read,
        has_attachments=len(attachments) > 0,
        attachments=_attachments_to_schema(attachments),
        thread_id=thread_info.get("thread_id"),
        processing_status=processing_status,
        processing_error=processing_error,
    )
