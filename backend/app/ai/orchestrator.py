"""Lightweight deterministic AI orchestration (Phase 4).

Orchestrates the six intelligence capabilities for a single email:

1. Classification
2. Priority Detection
3. Summarization
4. Intent Extraction
5. Action-Item Extraction
6. Sentiment and Tone Analysis

Capabilities execute sequentially (not in parallel) on the local
qwen2.5:3b model. One service failure does not invalidate other
successful analyses. Results are persisted per capability with
fingerprint-based caching for reuse.

Phase 4 does NOT use LangGraph; LangGraph orchestration is deferred
to Phase 5.
"""

import json
import logging
import time
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from app.ai.config import MAX_CONTEXT_TOKENS, TOTAL_ANALYSIS_TIMEOUT
from app.ai.repositories.intelligence import IntelligenceRepository
from app.ai.repositories.job import JobRepository
from app.ai.services.action_items import ActionsService
from app.ai.services.base import BaseAIService, compute_email_content_hash, truncate_text
from app.ai.services.classification import ClassificationService
from app.ai.services.intent import IntentService
from app.ai.services.priority import PriorityService
from app.ai.services.sentiment import SentimentToneService
from app.ai.services.summarization import SummarizationService
from app.database.models.ai_analysis_job import AIAnalysisJobItem
from app.database.session import session_scope
from app.schemas.processed_email import ProcessedEmail
from sqlalchemy.orm import Session

logger = logging.getLogger("mailmind.ai.orchestrator")

# Capability service registry: analysis_type -> service class
CAPABILITY_SERVICES: Dict[str, type] = {
    "classification": ClassificationService,
    "priority": PriorityService,
    "summary": SummarizationService,
    "intent": IntentService,
    "actions": ActionsService,
    "sentiment": SentimentToneService,
}

ALL_CAPABILITIES: List[str] = list(CAPABILITY_SERVICES.keys())


# Prompt builder mapping: analysis_type -> (subject, sender_email, plain_text_body) -> prompt
def _build_classification_prompt(subject, sender_email, plain_text_body):
    from app.ai.prompts.classification import build_prompt
    return build_prompt(subject=subject, sender_email=sender_email, plain_text_body=plain_text_body)


def _build_priority_prompt(subject, sender_email, plain_text_body):
    from app.ai.prompts.priority import build_prompt
    return build_prompt(subject=subject, sender_email=sender_email, plain_text_body=plain_text_body)


def _build_summarization_prompt(subject, sender_email, plain_text_body):
    from app.ai.prompts.summarization import build_prompt
    return build_prompt(subject=subject, sender_email=sender_email, plain_text_body=plain_text_body)


def _build_intent_prompt(subject, sender_email, plain_text_body):
    from app.ai.prompts.intent import build_prompt
    return build_prompt(subject=subject, sender_email=sender_email, plain_text_body=plain_text_body)


def _build_actions_prompt(subject, sender_email, plain_text_body):
    from app.ai.prompts.actions import build_prompt
    return build_prompt(subject=subject, sender_email=sender_email, plain_text_body=plain_text_body)


def _build_sentiment_prompt(subject, sender_email, plain_text_body):
    from app.ai.prompts.sentiment import build_prompt
    return build_prompt(subject=subject, sender_email=sender_email, plain_text_body=plain_text_body)


PROMPT_BUILDERS: Dict[str, Callable] = {
    "classification": _build_classification_prompt,
    "priority": _build_priority_prompt,
    "summary": _build_summarization_prompt,
    "intent": _build_intent_prompt,
    "actions": _build_actions_prompt,
    "sentiment": _build_sentiment_prompt,
}


class IntelligenceOrchestrator:
    """Lightweight deterministic orchestrator for AI intelligence analysis.

    Analyzes a single email across requested capabilities sequentially.
    Each capability is independently tested and maintainable. One service
    failure does not invalidate other successful analyses.

    Fingerprint-based result reuse: if a successful result with the same
    fingerprint already exists, LLM invocation is skipped.
    """

    def __init__(self) -> None:
        self.services: Dict[str, BaseAIService] = {}
        self._init_services()

    def _init_services(self) -> None:
        """Initialize all capability services (single instances, reused)."""
        for cap_type, svc_class in CAPABILITY_SERVICES.items():
            self.services[cap_type] = svc_class()

    def analyze_email(
        self,
        *,
        email: ProcessedEmail,
        capabilities: Optional[List[str]] = None,
        job_item_id: Optional[int] = None,
        job_repo: Optional[JobRepository] = None,
        intel_repo: Optional[IntelligenceRepository] = None,
        session: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Analyze a single email across requested capabilities.

        Args:
            email: The ProcessedEmail to analyze.
            capabilities: List of capability types to run. Defaults to all.
            job_item_id: Optional job item ID for persistence tracking.
            job_repo: Optional JobRepository for updating item status.
            intel_repo: Optional IntelligenceRepository for persistence.
            session: Optional SQLAlchemy session. If provided, uses this
                session instead of creating a new session_scope.

        Returns:
            Dict with keys:
                - email_id: int
                - results: dict mapping capability type to result dict
                - errors: dict mapping capability type to error info
                - completed: list of completed capability types
                - skipped: list of skipped capability types
                - job_status: str ("complete", "partial", "failed")
        """
        if intel_repo is None:
            intel_repo = IntelligenceRepository()
        if job_repo is None:
            job_repo = JobRepository()

        caps = capabilities or ALL_CAPABILITIES
        results: Dict[str, Any] = {}
        errors: Dict[str, str] = {}
        completed: List[str] = []
        skipped: List[str] = []

        subject = email.subject or ""
        sender_email = email.sender_email or ""
        plain_text_body = email.text_body or ""
        html_body = email.html_body or ""
        recipients = ", ".join(
            [r.email_address or "" for r in (email.to_recipients or [])]
        )
        try:
            attachment_filenames = ", ".join(
                [a.filename or "" for a in (email.attachments or [])]
            )
        except Exception:
            attachment_filenames = ""

        start_time = time.time()
        total_timeout = TOTAL_ANALYSIS_TIMEOUT

        # Use provided session or create a new one
        if session is not None:
            return self._analyze_email_with_session(
                session=session,
                email=email,
                caps=caps,
                job_item_id=job_item_id,
                job_repo=job_repo,
                intel_repo=intel_repo,
                start_time=start_time,
                total_timeout=total_timeout,
                subject=subject,
                sender_email=sender_email,
                plain_text_body=plain_text_body,
                html_body=html_body,
                recipients=recipients,
                attachment_filenames=attachment_filenames,
            )

        with session_scope() as session:
            return self._analyze_email_with_session(
                session=session,
                email=email,
                caps=caps,
                job_item_id=job_item_id,
                job_repo=job_repo,
                intel_repo=intel_repo,
                start_time=start_time,
                total_timeout=total_timeout,
                subject=subject,
                sender_email=sender_email,
                plain_text_body=plain_text_body,
                html_body=html_body,
                recipients=recipients,
                attachment_filenames=attachment_filenames,
            )

    def _analyze_email_with_session(
        self,
        *,
        session: Session,
        email: ProcessedEmail,
        caps: List[str],
        job_item_id: Optional[int] = None,
        job_repo: Optional[JobRepository] = None,
        intel_repo: Optional[IntelligenceRepository] = None,
        start_time: float,
        total_timeout: float,
        subject: str,
        sender_email: str,
        plain_text_body: str,
        html_body: str,
        recipients: str,
        attachment_filenames: str,
    ) -> Dict[str, Any]:
        """Internal implementation with database session."""
        results: Dict[str, Any] = {}
        errors: Dict[str, str] = {}
        completed: List[str] = []
        skipped: List[str] = []

        for cap_type in caps:
            # Check total timeout
            if time.time() - start_time > total_timeout:
                errors[cap_type] = "timeout"
                continue

            service = self.services.get(cap_type)
            if service is None:
                errors[cap_type] = "unknown_capability"
                continue

            # Compute fingerprint
            email_content_hash = compute_email_content_hash(
                subject=subject,
                sender_email=sender_email,
                recipients=recipients,
                plain_text_body=plain_text_body,
                html_body=html_body,
                attachment_filenames=attachment_filenames,
            )
            fingerprint = service.compute_fingerprint(email_content_hash)

            # Step 1: Check cache for existing successful result
            cached = intel_repo.get_intelligence_result(
                session,
                email_id=email.id,
                analysis_type=cap_type,
                fingerprint=fingerprint,
            )

            if cached is not None:
                # Reuse existing successful result - no LLM invocation
                try:
                    result_data = json.loads(cached.result_json)
                except json.JSONDecodeError:
                    result_data = {"error": "cached result corrupt"}

                results[cap_type] = result_data
                completed.append(cap_type)

                # Persist capability state as completed (reuse) only if we
                # have a job context; standalone analysis doesn't persist
                # capability state.
                if job_item_id is not None:
                    intel_repo.upsert_capability(
                        session,
                        job_item_id=job_item_id,
                        analysis_type=cap_type,
                        fingerprint=fingerprint,
                        status="completed",
                        attempt_count=1,
                        started_at=datetime.utcnow(),
                        completed_at=datetime.utcnow(),
                    )
                continue

            # Step 2: Invoke LLM via service
            truncated_body, _ = truncate_text(
                plain_text_body or "", MAX_CONTEXT_TOKENS
            )
            prompt_builder = PROMPT_BUILDERS.get(cap_type)
            if prompt_builder is None:
                errors[cap_type] = "no_prompt_builder"
                continue

            prompt = prompt_builder(
                subject=subject,
                sender_email=sender_email,
                plain_text_body=truncated_body,
            )

            try:
                raw_result = service.analyze_with_retry(prompt, service._schema_class)

                # Validate evidence and build result dict
                result_dict = raw_result.model_dump()
                results[cap_type] = result_dict
                completed.append(cap_type)

                # Persist intelligence result
                intel_repo.save_intelligence_result(
                    session,
                    email_id=email.id,
                    analysis_type=cap_type,
                    fingerprint=fingerprint,
                    result_json=json.dumps(result_dict),
                    model_identity=service.model_identity,
                    model_digest=service.model_digest,
                    prompt_version=service.prompt_version,
                    output_schema_version=service.output_schema_version,
                    truncation_strategy_version=service.truncation_strategy_version,
                )

                # Mark capability completed (only if we have job context)
                if job_item_id is not None:
                    intel_repo.upsert_capability(
                        session,
                        job_item_id=job_item_id,
                        analysis_type=cap_type,
                        fingerprint=fingerprint,
                        status="completed",
                        attempt_count=1,
                        started_at=datetime.utcnow(),
                        completed_at=datetime.utcnow(),
                    )

            except Exception as exc:
                logger.error(
                    "Capability %s failed for email %s: %s",
                    cap_type, email.id, exc
                )
                errors[cap_type] = str(exc)
                # Only persist capability state if we have job context
                if job_item_id is not None:
                    intel_repo.upsert_capability(
                        session,
                        job_item_id=job_item_id,
                        analysis_type=cap_type,
                        fingerprint=fingerprint,
                        status="failed",
                        attempt_count=1,
                        latest_error_code=type(exc).__name__,
                        latest_error_message=str(exc),
                        started_at=datetime.utcnow(),
                        completed_at=datetime.utcnow(),
                    )

        # Determine overall job status
        if len(completed) == len(caps):
            job_status = "complete"
        elif len(completed) > 0:
            job_status = "partial"
        else:
            job_status = "failed"

        return {
            "email_id": email.id,
            "results": results,
            "errors": errors,
            "completed": completed,
            "skipped": skipped,
            "job_status": job_status,
        }
