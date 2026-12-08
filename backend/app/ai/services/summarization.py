"""Email summarization service."""

from app.ai.config import ai_settings, MAX_CONTEXT_TOKENS, OUTPUT_SCHEMA_VERSION
from app.ai.prompts.summarization import (
    PROMPT_VERSION as PROMPT_VERSION_SUM,
    build_prompt as build_summary_prompt,
)
from app.ai.schemas.summarization import SummaryResult
from app.ai.services.base import BaseAIService, compute_email_content_hash, truncate_text


class SummarizationService(BaseAIService):
    """Summarizes emails into short, detailed, and key-points formats."""

    _schema_class = SummaryResult

    def __init__(self, settings=None) -> None:
        super().__init__(
            analysis_type="summary",
            prompt_version=PROMPT_VERSION_SUM,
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
    ) -> SummaryResult:
        email_content_hash = compute_email_content_hash(
            subject=subject,
            sender_email=sender_email,
            recipients=recipients,
            plain_text_body=plain_text_body,
            html_body=html_body,
            attachment_filenames=attachment_filenames,
        )
        fingerprint = self.compute_fingerprint(email_content_hash)

        truncated_body, was_truncated = truncate_text(
            plain_text_body or "", MAX_CONTEXT_TOKENS
        )
        prompt = build_summary_prompt(
            subject=subject,
            sender_email=sender_email,
            plain_text_body=truncated_body,
        )

        raw_result = self.analyze_with_retry(prompt, SummaryResult)

        # If truncated, append truncation notice to disclaimer
        disclaimer = raw_result.disclaimer
        if was_truncated:
            disclaimer += " Email content was truncated for analysis."

        return SummaryResult(
            short=raw_result.short,
            detailed=raw_result.detailed,
            key_points=raw_result.key_points,
            disclaimer=disclaimer,
        )

