"""Pydantic schemas for email thread relationships."""

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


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
