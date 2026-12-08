"""Repository for AI intelligence results and capability execution state.

Handles:
- AIIntelligenceResult: successful, validated AI outputs (cached by fingerprint)
- AIAnalysisJobCapability: current capability execution state
- AIAnalysisCapabilityAttempt: append-only attempt history

All persistence is additive; successful results are never overwritten.
"""

import logging
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.ai.repositories.base import BaseAIRepository
from app.database.models.ai_analysis_job import (
    AIAnalysisJobCapability,
    AIAnalysisCapabilityAttempt,
)
from app.database.models.ai_intelligence_result import AIIntelligenceResult

logger = logging.getLogger("mailmind.ai.repositories.intelligence")


class IntelligenceRepository(BaseAIRepository):
    """Repository for AI intelligence results and capability state."""

    # ------------------------------------------------------------------
    # AIIntelligenceResult (successful, validated outputs)
    # ------------------------------------------------------------------

    def get_intelligence_result(
        self,
        session: Session,
        *,
        email_id: int,
        analysis_type: str,
        fingerprint: str,
    ) -> Optional[AIIntelligenceResult]:
        """Retrieve a successful result by email, type, and fingerprint."""
        stmt = select(AIIntelligenceResult).where(
            AIIntelligenceResult.email_id == email_id,
            AIIntelligenceResult.analysis_type == analysis_type,
            AIIntelligenceResult.fingerprint == fingerprint,
        )
        return session.execute(stmt).scalar_one_or_none()

    def save_intelligence_result(
        self,
        session: Session,
        *,
        email_id: int,
        analysis_type: str,
        fingerprint: str,
        result_json: str,
        model_identity: str,
        model_digest: Optional[str],
        prompt_version: str,
        output_schema_version: str,
        truncation_strategy_version: str,
    ) -> AIIntelligenceResult:
        """Insert a successful intelligence result.

        Uses INSERT ... ON CONFLICT DO NOTHING so that concurrent inserts
        with the same fingerprint never overwrite an existing result.
        If a row already exists, the existing row is returned unchanged.
        """
        stmt = sqlite_insert(AIIntelligenceResult).values(
            email_id=email_id,
            analysis_type=analysis_type,
            fingerprint=fingerprint,
            result_json=result_json,
            model_identity=model_identity,
            model_digest=model_digest,
            prompt_version=prompt_version,
            output_schema_version=output_schema_version,
            truncation_strategy_version=truncation_strategy_version,
            completed_at=datetime.utcnow(),
        )
        stmt = stmt.on_conflict_do_nothing(
            index_elements=[
                AIIntelligenceResult.email_id,
                AIIntelligenceResult.analysis_type,
                AIIntelligenceResult.fingerprint,
            ]
        )
        session.execute(stmt)
        session.flush()

        # Return the existing or newly inserted row
        return self.get_intelligence_result(
            session,
            email_id=email_id,
            analysis_type=analysis_type,
            fingerprint=fingerprint,
        )

    # ------------------------------------------------------------------
    # AIAnalysisJobCapability (current capability execution state)
    # ------------------------------------------------------------------

    def get_capability(
        self,
        session: Session,
        *,
        job_item_id: int,
        analysis_type: str,
        fingerprint: str,
    ) -> Optional[AIAnalysisJobCapability]:
        """Retrieve capability state by job item, type, and fingerprint."""
        stmt = select(AIAnalysisJobCapability).where(
            AIAnalysisJobCapability.job_item_id == job_item_id,
            AIAnalysisJobCapability.analysis_type == analysis_type,
            AIAnalysisJobCapability.fingerprint == fingerprint,
        )
        return session.execute(stmt).scalar_one_or_none()

    def upsert_capability(
        self,
        session: Session,
        *,
        job_item_id: int,
        analysis_type: str,
        fingerprint: str,
        status: str,
        attempt_count: int = 1,
        latest_error_code: Optional[str] = None,
        latest_error_message: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ) -> AIAnalysisJobCapability:
        """Insert or update capability state.

        Unique constraint: (job_item_id, analysis_type, fingerprint).
        Updates attempt_count and timestamps on conflict.
        """
        existing = self.get_capability(
            session,
            job_item_id=job_item_id,
            analysis_type=analysis_type,
            fingerprint=fingerprint,
        )

        if existing:
            existing.status = status
            existing.attempt_count = attempt_count
            existing.latest_error_code = latest_error_code
            existing.latest_error_message = latest_error_message
            if started_at is not None:
                existing.started_at = started_at
            if completed_at is not None:
                existing.completed_at = completed_at
            session.add(existing)
            session.flush()
            return existing

        capability = AIAnalysisJobCapability(
            job_item_id=job_item_id,
            analysis_type=analysis_type,
            fingerprint=fingerprint,
            status=status,
            attempt_count=attempt_count,
            latest_error_code=latest_error_code,
            latest_error_message=latest_error_message,
            started_at=started_at,
            completed_at=completed_at,
        )
        session.add(capability)
        session.flush()
        return capability

    def mark_capability_completed(
        self,
        session: Session,
        *,
        job_item_id: int,
        analysis_type: str,
        fingerprint: str,
    ) -> Optional[AIAnalysisJobCapability]:
        """Mark a capability as completed."""
        cap = self.get_capability(
            session,
            job_item_id=job_item_id,
            analysis_type=analysis_type,
            fingerprint=fingerprint,
        )
        if cap:
            cap.status = "completed"
            cap.completed_at = datetime.utcnow()
            session.add(cap)
            session.flush()
        return cap

    def mark_capability_failed(
        self,
        session: Session,
        *,
        job_item_id: int,
        analysis_type: str,
        fingerprint: str,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Optional[AIAnalysisJobCapability]:
        """Mark a capability as failed."""
        cap = self.get_capability(
            session,
            job_item_id=job_item_id,
            analysis_type=analysis_type,
            fingerprint=fingerprint,
        )
        if cap:
            cap.status = "failed"
            cap.latest_error_code = error_code
            cap.latest_error_message = error_message
            cap.completed_at = datetime.utcnow()
            session.add(cap)
            session.flush()
        return cap

    # ------------------------------------------------------------------
    # AIAnalysisCapabilityAttempt (append-only history)
    # ------------------------------------------------------------------

    def record_attempt(
        self,
        session: Session,
        *,
        job_item_id: int,
        capability_type: str,
        attempt_number: int,
        fingerprint: str,
        status: str,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ) -> AIAnalysisCapabilityAttempt:
        """Insert an append-only attempt record."""
        attempt = AIAnalysisCapabilityAttempt(
            job_item_id=job_item_id,
            capability_type=capability_type,
            attempt_number=attempt_number,
            fingerprint=fingerprint,
            status=status,
            error_code=error_code,
            error_message=error_message,
            started_at=started_at or datetime.utcnow(),
            completed_at=completed_at,
        )
        session.add(attempt)
        session.flush()
        return attempt

    def get_attempts_for_capability(
        self,
        session: Session,
        *,
        job_item_id: int,
        capability_type: str,
    ) -> List[AIAnalysisCapabilityAttempt]:
        """Retrieve all attempts for a capability, ordered by attempt number."""
        stmt = (
            select(AIAnalysisCapabilityAttempt)
            .where(
                AIAnalysisCapabilityAttempt.job_item_id == job_item_id,
                AIAnalysisCapabilityAttempt.capability_type == capability_type,
            )
            .order_by(AIAnalysisCapabilityAttempt.attempt_number)
        )
        return list(session.execute(stmt).scalars().all())
