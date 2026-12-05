"""Pydantic schemas for email metadata and mailbox folders."""

from typing import List, Optional

from pydantic import BaseModel, Field


class FolderInfo(BaseModel):
    """A mailbox folder."""

    name: str
    readonly: bool = False


class EmailMetadata(BaseModel):
    """Basic metadata for a single email message."""

    uid: str = Field(..., description="IMAP unique identifier for the message")
    message_id: Optional[str] = Field(None, description="RFC 822 Message-ID header")
    sender: Optional[str] = None
    recipient: Optional[str] = None
    subject: Optional[str] = None
    date: Optional[str] = None
    read: bool = False


class InboxListResponse(BaseModel):
    """Paginated list of recent inbox message metadata."""

    messages: List[EmailMetadata] = Field(default_factory=list)
    total_returned: int
    limit: int
    folder: str = "INBOX"
