"""Pydantic schemas for processed email records.

These schemas describe the structured output of the email-processing
pipeline. They are separate from the SQLAlchemy database models to keep
API concerns distinct from persistence concerns.

Email body content is included only when explicitly requested; callers
can request metadata-only responses to minimize content retention and
transmission.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EmailRecipient(BaseModel):
    """A single email recipient (To / Cc / Bcc)."""

    model_config = ConfigDict(from_attributes=True)

    display_name: Optional[str] = Field(
        None, description="Display name from the header, if present"
    )
    email_address: Optional[str] = Field(
        None, description="Normalized email address"
    )
    recipient_type: str = Field(
        "to", description="One of: to, cc, bcc"
    )


class EmailAttachment(BaseModel):
    """Metadata for a single email attachment (no binary content)."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = Field(None, description="Database row id")
    filename: str = Field(..., description="Attachment filename (untrusted input)")
    content_type: Optional[str] = Field(
        None, description="Declared MIME content type"
    )
    disposition: Optional[str] = Field(
        None, description="Content-Disposition (attachment / inline)"
    )
    size_bytes: Optional[int] = Field(
        None, description="Attachment size in bytes"
    )
    content_id: Optional[str] = Field(
        None, description="Content-ID header, if present"
    )
    is_inline: bool = Field(False, description="Whether the attachment is inline")


class EmailThread(BaseModel):
    """Thread relationship information for an email."""

    model_config = ConfigDict(from_attributes=True)

    thread_id: str = Field(..., description="Stable thread identifier")
    message_ids: List[str] = Field(
        default_factory=list, description="Message-IDs in this thread"
    )
    parent_message_id: Optional[str] = Field(
        None, description="In-Reply-To target, if any"
    )
    latest_message_id: Optional[str] = Field(
        None, description="Most recent message ID in the thread"
    )


class ProcessedEmail(BaseModel):
    """A fully normalized, processed email record."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = Field(None, description="Database row id")
    account_id: str = Field(..., description="Stable account identifier (hash)")
    mailbox: str = Field("INBOX", description="Mailbox folder name")
    uid: str = Field(..., description="IMAP unique identifier")
    uid_validity: Optional[str] = Field(
        None, description="IMAP UIDVALIDITY for this mailbox session"
    )
    message_id: Optional[str] = Field(None, description="RFC 822 Message-ID header")
    in_reply_to: Optional[str] = Field(
        None, description="In-Reply-To header value"
    )
    references: Optional[List[str]] = Field(
        default_factory=list, description="List of Message-IDs from References header"
    )
    subject: Optional[str] = Field(None, description="Email subject")
    sender_name: Optional[str] = Field(None, description="Sender display name")
    sender_email: Optional[str] = Field(None, description="Sender email address")
    to_recipients: List[EmailRecipient] = Field(default_factory=list)
    cc_recipients: List[EmailRecipient] = Field(default_factory=list)
    bcc_recipients: List[EmailRecipient] = Field(default_factory=list)
    reply_to: Optional[str] = Field(None, description="Reply-To header value")
    received_at: Optional[datetime] = Field(
        None, description="When the message was received (UTC)"
    )
    sent_at: Optional[datetime] = Field(
        None, description="Date header value parsed to UTC"
    )
    text_body: Optional[str] = Field(
        None, description="Extracted plain-text body"
    )
    html_body: Optional[str] = Field(
        None, description="Extracted HTML body (if present)"
    )
    normalized_text_body: Optional[str] = Field(
        None, description="Sanitized plain-text rendering of the body"
    )
    body_content_type: Optional[str] = Field(
        None, description="Primary body MIME type (text/plain / text/html)"
    )
    is_read: bool = Field(False, description="IMAP \\Seen flag")
    has_attachments: bool = Field(False, description="Whether attachments exist")
    attachments: List[EmailAttachment] = Field(default_factory=list)
    thread_id: Optional[str] = Field(None, description="Computed thread identifier")
    processing_status: str = Field("processed", description="Processing pipeline status")
    processing_error: Optional[str] = Field(
        None, description="Error message if processing failed"
    )
    created_at: Optional[datetime] = Field(None, description="Record creation time (UTC)")
    updated_at: Optional[datetime] = Field(None, description="Last update time (UTC)")


class ProcessedEmailListItem(BaseModel):
    """Lightweight list view of a processed email (no body content)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: str
    mailbox: str
    uid: str
    message_id: Optional[str] = None
    subject: Optional[str] = None
    sender_name: Optional[str] = None
    sender_email: Optional[str] = None
    received_at: Optional[datetime] = None
    is_read: bool = False
    has_attachments: bool = False
    thread_id: Optional[str] = None
    processing_status: str = "processed"
