"""Repository for AI analysis jobs and job items.

Handles:
- AIAnalysisJob: batch job lifecycle (pending, processing, complete, etc.)
- AIAnalysisJobItem: per-email analysis item within a job
"""

import logging
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.repositories.base import BaseAIRepository
from app.database.models.ai_analysis_job import (
    AIAnalysisJob,
    AIAnalysisJobItem,
)

logger = logging.getLogger("mailmind.ai.repositories.job")


class JobRepository(BaseAIRepository):
    """Repository for AI analysis jobs and per-email job items."""

    # ------------------------------------------------------------------
    # AIAnalysisJob
    # ------------------------------------------------------------------

    def create_job(
        self,
        session: Session,
        *,
        owner_id: str,
    ) -> AIAnalysisJob:
        """Create a new pending analysis job."""
        job = AIAnalysisJob(owner_id=owner_id, status="pending")
        session.add(job)
        session.flush()
        logger.info("Created AI analysis job id=%s owner=%s", job.id, owner_id)
        return job

    def get_job(self, session: Session, *, job_id: int) -> Optional[AIAnalysisJob]:
        """Retrieve a job by ID."""
        return session.get(AIAnalysisJob, job_id)

    def get_pending_jobs(self, session: Session) -> List[AIAnalysisJob]:
        """Retrieve all pending or processing jobs (for startup recovery)."""
        stmt = select(AIAnalysisJob).where(
            AIAnalysisJob.status.in_(["pending", "processing"])
        )
        return list(session.execute(stmt).scalars().all())

    def update_job_status(
        self,
        session: Session,
        *,
        job_id: int,
        status: str,
        error_message: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ) -> Optional[AIAnalysisJob]:
        """Update job status and timestamps."""
        job = session.get(AIAnalysisJob, job_id)
        if not job:
            return None
        job.status = status
        job.error_message = error_message
        if started_at is not None:
            job.started_at = started_at
        if completed_at is not None:
            job.completed_at = completed_at
        session.add(job)
        session.flush()
        return job

    # ------------------------------------------------------------------
    # AIAnalysisJobItem
    # ------------------------------------------------------------------

    def create_job_item(
        self,
        session: Session,
        *,
        job_id: int,
        email_id: int,
    ) -> AIAnalysisJobItem:
        """Create a new job item (email to analyze within a job)."""
        item = AIAnalysisJobItem(job_id=job_id, email_id=email_id, status="pending")
        session.add(item)
        session.flush()
        return item

    def get_job_item(
        self, session: Session, *, item_id: int
    ) -> Optional[AIAnalysisJobItem]:
        """Retrieve a job item by ID."""
        return session.get(AIAnalysisJobItem, item_id)

    def get_job_items(self, session: Session, *, job_id: int) -> List[AIAnalysisJobItem]:
        """Retrieve all items for a job."""
        stmt = select(AIAnalysisJobItem).where(AIAnalysisJobItem.job_id == job_id)
        return list(session.execute(stmt).scalars().all())

    def update_item_status(
        self,
        session: Session,
        *,
        item_id: int,
        status: str,
        error_message: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ) -> Optional[AIAnalysisJobItem]:
        """Update job item status and timestamps."""
        item = session.get(AIAnalysisJobItem, item_id)
        if not item:
            return None
        item.status = status
        item.error_message = error_message
        if started_at is not None:
            item.started_at = started_at
        if completed_at is not None:
            item.completed_at = completed_at
        session.add(item)
        session.flush()
        return item
