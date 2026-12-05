"""SQLAlchemy ORM model for processed email records.

Stored fields are limited to structured metadata and extracted text
content. Raw MIME/RFC822 message bodies are NOT stored to minimize
email content retention. Credentials are never stored.

Uniqueness:
- An IMAP UID is only unique within (account, mailbox, uid_validity).
- The unique constraint on (account_id, mailbox, uid_validity, uid)
  enforces this correctly.
- Message-ID is indexed as a secondary dedup signal but is NOT used as
  the primary key because it may be absent or unreliable.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class ProcessedEmail(Base):
    """A normalized, processed email record."""

    __tablename__ = "processed_emails"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    mailbox: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    uid: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    uid_validity: Mapped[Optional[str]] = mapped_column(
        String(120), index=True, nullable=True
    )
    message_id: Mapped[Optional[str]] = mapped_column(
        String(255), index=True, nullable=True
    )
    in_reply_to: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    references: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    subject: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sender_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    to_recipients: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    cc_recipients: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    bcc_recipients: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    reply_to: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    received_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    text_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    html_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    normalized_text_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    body_content_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_attachments: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    thread_id: Mapped[Optional[str]] = mapped_column(String(120), index=True, nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(40), default="processed", nullable=False
    )
    processing_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "account_id",
            "mailbox",
            "uid_validity",
            "uid",
            name="uq_processed_email_account_mailbox_uid",
        ),
        Index(
            "ix_processed_email_account_uid",
            "account_id",
            "uid",
        ),
    )

    attachments: Mapped[list["EmailAttachment"]] = relationship(
        "EmailAttachment",
        back_populates="email",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ProcessedEmail id={self.id} uid={self.uid} mailbox={self.mailbox}>"
