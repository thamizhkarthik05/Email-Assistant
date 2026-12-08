"""SQLAlchemy ORM models for AI analysis job orchestration.

Tracks batch jobs, per-email items, per-capability execution states,
and append-only attempt history.

All tables are additive to the existing Phase 1–3 schema.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class AIAnalysisJob(Base):
    """Batch analysis job record.

    Created when a user requests analysis of one or more emails.
    The job persists in SQLite even if the process restarts; the
    worker picks up pending/processing jobs on startup.
    """

    __tablename__ = "ai_analysis_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<AIAnalysisJob id={self.id} status={self.status}>"


class AIAnalysisJobItem(Base):
    """Per-email analysis item within a batch job.

    Each row represents one email to analyze within a job.
    """

    __tablename__ = "ai_analysis_job_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("ai_analysis_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    email_id: Mapped[int] = mapped_column(
        ForeignKey("processed_emails.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        Index(
            "ix_ai_analysis_job_item_job_email",
            "job_id",
            "email_id",
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<AIAnalysisJobItem id={self.id} job_id={self.job_id} email_id={self.email_id} status={self.status}>"


class AIAnalysisJobCapability(Base):
    """Per-capability execution state within a job item.

    Tracks current status, attempt count, latest error, and fingerprint.
    Does NOT store the final intelligence result payload — that lives in
    AIIntelligenceResult.
    """

    __tablename__ = "ai_analysis_job_capabilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_item_id: Mapped[int] = mapped_column(
        ForeignKey("ai_analysis_job_items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    analysis_type: Mapped[str] = mapped_column(
        String(30), index=True, nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )
    latest_error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    latest_error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "job_item_id",
            "analysis_type",
            "fingerprint",
            name="uq_ai_job_capability_item_type_fingerprint",
        ),
        Index(
            "ix_ai_job_capability_item_type",
            "job_item_id",
            "analysis_type",
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<AIAnalysisJobCapability item_id={self.job_item_id} type={self.analysis_type} status={self.status}>"


class AIAnalysisCapabilityAttempt(Base):
    """Append-only attempt history for a capability execution.

    Never overwrites earlier attempts. A new row is inserted for every
    attempt, successful or not.
    """

    __tablename__ = "ai_analysis_capability_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_item_id: Mapped[int] = mapped_column(
        ForeignKey("ai_analysis_job_items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    capability_type: Mapped[str] = mapped_column(
        String(30), index=True, nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True
    )
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        Index(
            "ix_ai_capability_attempt_item_type",
            "job_item_id",
            "capability_type",
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<AIAnalysisCapabilityAttempt item_id={self.job_item_id} type={self.capability_type} attempt={self.attempt_number} status={self.status}>"

