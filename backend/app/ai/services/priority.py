"""Email priority detection service."""

from typing import Any, Dict, Optional

from app.ai.config import ai_settings, MAX_CONTEXT_TOKENS, OUTPUT_SCHEMA_VERSION
from app.ai.prompts.priority import (
    PROMPT_VERSION as PROMPT_VERSION_PRI,
    build_prompt as build_priority_prompt,
)
from app.ai.schemas.priority import PriorityResult
from app.ai.services.base import BaseAIService, compute_email_content_hash, truncate_text


class PriorityService(BaseAIService):
    """Detects email priority: Critical, High, Medium, Low, or Unknown."""

    _schema_class = PriorityResult

    def __init__(self, settings=None) -> None:
        super().__init__(
            analysis_type="priority",
            prompt_version=PROMPT_VERSION_PRI,
            output_schema_version=OUTPUT_SCHEMA_VERSION,
            settings=settings,
        )

    def analyze(
        self,
        *,
        subject: str,
        sender_email: str,
        plain_text_body: str,
        html_body: str = "",
        attachment_filenames: str = "",
        recipients: str = "",
    ) -> PriorityResult:
        email_content_hash = compute_email_content_hash(
            subject=subject,
            sender_email=sender_email,
            recipients=recipients,
            plain_text_body=plain_text_body,
            html_body=html_body,
            attachment_filenames=attachment_filenames,
        )
        fingerprint = self.compute_fingerprint(email_content_hash)

        truncated_body, _ = truncate_text(plain_text_body or "", MAX_CONTEXT_TOKENS)
        prompt = build_priority_prompt(
            subject=subject,
            sender_email=sender_email,
            plain_text_body=truncated_body,
        )

        raw_result = self.analyze_with_retry(prompt, PriorityResult)

        full_email_text = f"{subject or ''} {sender_email or ''} {plain_text_body or ''}"
        evidence, match_type, verification_status, match_score = self.validate_evidence(
            raw_result.evidence, full_email_text
        )

        return PriorityResult(
            level=raw_result.level,
            confidence=raw_result.confidence,
            evidence=evidence,
            explanation=raw_result.explanation,
        )

