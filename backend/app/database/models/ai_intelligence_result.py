"""SQLAlchemy ORM model for successful AI intelligence analysis results.

Stores validated, successfully completed analysis outputs for emails.
Results are immutable per (email_id, analysis_type, fingerprint) so that
a retry with the same fingerprint never overwrites an existing success.

Success results are cached here keyed by fingerprint, enabling result
reuse across jobs without re-invoking the LLM.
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


class AIIntelligenceResult(Base):
    """A successfully completed AI intelligence analysis result.

    One row per (email_id, analysis_type, fingerprint). Once stored,
    the result is considered immutable for that fingerprint.
    """

    __tablename__ = "ai_intelligence_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email_id: Mapped[int] = mapped_column(
        ForeignKey("processed_emails.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    analysis_type: Mapped[str] = mapped_column(
        String(30), index=True, nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    model_identity: Mapped[str] = mapped_column(String(100), nullable=False)
    model_digest: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False)
    output_schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    truncation_strategy_version: Mapped[str] = mapped_column(String(50), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "email_id",
            "analysis_type",
            "fingerprint",
            name="uq_ai_intelligence_result_email_type_fingerprint",
        ),
        Index(
            "ix_ai_intelligence_result_email_type",
            "email_id",
            "analysis_type",
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<AIIntelligenceResult email_id={self.email_id} type={self.analysis_type}>"

