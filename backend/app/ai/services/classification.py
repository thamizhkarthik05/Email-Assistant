"""Email classification service."""

from typing import Any, Dict, Optional

from app.ai.config import ai_settings, MAX_CONTEXT_TOKENS, OUTPUT_SCHEMA_VERSION
from app.ai.prompts.classification import (
    PROMPT_VERSION as PROMPT_VERSION_CLS,
    build_prompt as build_classification_prompt,
)
from app.ai.schemas.classification import ClassificationResult
from app.ai.services.base import BaseAIService, compute_email_content_hash, truncate_text


class ClassificationService(BaseAIService):
    """Classifies emails into Primary, Social, Promotions, Updates,
    Forums, Spam-like, or Unknown."""

    _schema_class = ClassificationResult

    def __init__(self, settings=None) -> None:
        super().__init__(
            analysis_type="classification",
            prompt_version=PROMPT_VERSION_CLS,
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
    ) -> ClassificationResult:
        """Classify an email.

        Uses fingerprint-based caching: if a successful result with the
        same fingerprint already exists in AIIntelligenceResult, it is
        reused without LLM inference.
        """
        email_content_hash = compute_email_content_hash(
            subject=subject,
            sender_email=sender_email,
            recipients=recipients,
            plain_text_body=plain_text_body,
            html_body=html_body,
            attachment_filenames=attachment_filenames,
        )
        fingerprint = self.compute_fingerprint(email_content_hash)

        # Truncate body for LLM input
        truncated_body, _ = truncate_text(plain_text_body or "", MAX_CONTEXT_TOKENS)
        prompt = build_classification_prompt(
            subject=subject,
            sender_email=sender_email,
            plain_text_body=truncated_body,
        )

        # Note: cache lookup is done in the orchestrator/repository layer.
        # Here we invoke the LLM and validate evidence.
        raw_result = self.analyze_with_retry(prompt, ClassificationResult)

        # Validate evidence against full email text
        full_email_text = f"{subject or ''} {sender_email or ''} {plain_text_body or ''}"
        evidence, match_type, verification_status, match_score = self.validate_evidence(
            raw_result.evidence, full_email_text
        )

        return ClassificationResult(
            category=raw_result.category,
            confidence=raw_result.confidence,
            evidence=evidence,
            explanation=raw_result.explanation,
        )

