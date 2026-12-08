"""Database models package for MailMind AI.

Registers all ORM models with the shared ``Base`` metadata so that
``create_all()`` and schema discovery work across Phase 1–4 tables.
"""

from app.database.models import (
    ai_analysis_job,
    ai_intelligence_result,
    attachment_model,
    email_model,
    sync_state_model,
)

__all__ = [
    "ai_analysis_job",
    "ai_intelligence_result",
    "attachment_model",
    "email_model",
    "sync_state_model",
]
