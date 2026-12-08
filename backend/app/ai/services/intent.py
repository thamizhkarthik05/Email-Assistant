"""Email intent extraction service."""

from typing import Any, Dict, List

from app.ai.config import ai_settings, MAX_CONTEXT_TOKENS, OUTPUT_SCHEMA_VERSION
from app.ai.prompts.intent import (
    PROMPT_VERSION as PROMPT_VERSION_INT,
    build_prompt as build_intent_prompt,
)
from app.ai.schemas.intent import IntentResult
from app.ai.services.base import BaseAIService, compute_email_content_hash, truncate_text


class IntentService(BaseAIService):
    """Extracts email intent: requesting information, requesting action,
    providing information, scheduling, confirming, invitation, complaint,
    follow-up, approval, status update, other."""

    _schema_class = IntentResult

    def __init__(self, settings=None) -> None:
        super().__init__(
            analysis_type="intent",
            prompt_version=PROMPT_VERSION_INT,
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
    ) -> IntentResult:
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
        prompt = build_intent_prompt(
            subject=subject,
            sender_email=sender_email,
            plain_text_body=truncated_body,
        )

        raw_result = self.analyze_with_retry(prompt, IntentResult)

        full_email_text = f"{subject or ''} {sender_email or ''} {plain_text_body or ''}"

        # Validate evidence for primary intent
        primary_evidence = raw_result.evidence.get(raw_result.primary, "")
        primary_evidence, _, _, _ = self.validate_evidence(
            primary_evidence, full_email_text
        )

        # Validate secondary evidence
        secondary_evidence: Dict[str, str] = {}
        for intent_name, ev_text in raw_result.evidence.items():
            ev_text, _, _, _ = self.validate_evidence(ev_text, full_email_text)
            secondary_evidence[intent_name] = ev_text

        return IntentResult(
            primary=raw_result.primary,
            secondary=raw_result.secondary,
            confidence=raw_result.confidence,
            evidence={**{raw_result.primary: primary_evidence}, **secondary_evidence},
        )

