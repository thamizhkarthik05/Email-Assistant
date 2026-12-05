"""SQLAlchemy ORM model for email attachment metadata.

Attachment binaries are NOT stored. Only metadata is persisted so that
the frontend can display what attachments exist without retaining file
content. Filenames are treated as untrusted input.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class EmailAttachment(Base):
    """Metadata for a single email attachment."""

    __tablename__ = "email_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email_id: Mapped[int] = mapped_column(
        ForeignKey("processed_emails.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    disposition: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    content_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_inline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )

    email: Mapped["ProcessedEmail"] = relationship(
        "ProcessedEmail", back_populates="attachments"
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<EmailAttachment id={self.id} filename={self.filename}>"
