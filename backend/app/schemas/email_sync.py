"""Pydantic schemas for email synchronization state and results."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class EmailSyncState(BaseModel):
    """Synchronization state for one account/mailbox."""

    model_config = ConfigDict(from_attributes=True)

    account_id: str = Field(..., description="Stable account identifier (hash)")
    mailbox: str = Field("INBOX", description="Mailbox folder name")
    uid_validity: Optional[str] = Field(
        None, description="Last observed IMAP UIDVALIDITY"
    )
    last_processed_uid: Optional[str] = Field(
        None, description="Highest processed IMAP UID"
    )
    last_sync_at: Optional[datetime] = Field(
        None, description="Last successful sync time (UTC)"
    )
    sync_status: str = Field("idle", description="idle / syncing / completed / failed")
    error_message: Optional[str] = Field(
        None, description="Error from the last sync, if any"
    )


class SyncResult(BaseModel):
    """Result of a synchronization operation."""

    account_id: str
    mailbox: str
    messages_found: int = Field(0, description="Total messages in mailbox")
    messages_new: int = Field(0, description="Newly processed messages")
    messages_skipped: int = Field(0, description="Duplicate/already-processed messages")
    sync_status: str = Field("completed", description="Resulting sync status")
    error_message: Optional[str] = None
