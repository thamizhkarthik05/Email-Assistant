"""Database package for MailMind AI.

Provides SQLAlchemy-based SQLite persistence for processed emails,
attachment metadata, thread relationships, synchronization state,
and Phase 4 AI intelligence results and job tracking.

The database is a single local SQLite file. It is never deleted during
schema changes. Account identification uses a stable hash of the
normalized email address; credentials are never stored.

Importing this package registers all ORM models with the shared
``Base`` metadata so that ``create_all()`` and schema discovery work.
"""

from app.database.models import ai_analysis_job  # noqa: F401
from app.database.models import ai_intelligence_result  # noqa: F401
from app.database.models import attachment_model  # noqa: F401
from app.database.models import email_model  # noqa: F401
from app.database.models import sync_state_model  # noqa: F401

__all__ = [
    "ai_analysis_job",
    "ai_intelligence_result",
    "attachment_model",
    "email_model",
    "sync_state_model",
]
