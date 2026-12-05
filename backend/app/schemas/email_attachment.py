"""Pydantic schemas for email attachment metadata.

Attachment binaries are never included; only metadata is exposed.
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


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
