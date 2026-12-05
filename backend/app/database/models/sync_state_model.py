"""SQLAlchemy ORM model for synchronization state.

Tracks per-account/mailbox sync progress so that incremental
synchronization can resume safely after interruption without
re-downloading or duplicating messages.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class SyncState(Base):
    """Synchronization state for one account/mailbox."""

    __tablename__ = "sync_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    mailbox: Mapped[str] = mapped_column(String(120), nullable=False)
    uid_validity: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    last_processed_uid: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sync_status: Mapped[str] = mapped_column(String(40), default="idle", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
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
            name="uq_sync_state_account_mailbox",
        ),
        Index("ix_sync_state_account_mailbox", "account_id", "mailbox"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<SyncState account={self.account_id} mailbox={self.mailbox} status={self.sync_status}>"
