"""Email sentiment and tone analysis service."""

from app.ai.config import ai_settings, MAX_CONTEXT_TOKENS, OUTPUT_SCHEMA_VERSION
from app.ai.prompts.sentiment import (
    PROMPT_VERSION as PROMPT_VERSION_SENT,
    build_prompt as build_sentiment_prompt,
)
from app.ai.schemas.sentiment import SentimentToneResult
from app.ai.services.base import BaseAIService, compute_email_content_hash, truncate_text


class SentimentToneService(BaseAIService):
    """Analyzes email sentiment and tone."""

    _schema_class = SentimentToneResult

    def __init__(self, settings=None) -> None:
        super().__init__(
            analysis_type="sentiment",
            prompt_version=PROMPT_VERSION_SENT,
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
    ) -> SentimentToneResult:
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
        prompt = build_sentiment_prompt(
            subject=subject,
            sender_email=sender_email,
            plain_text_body=truncated_body,
        )

        raw_result = self.analyze_with_retry(prompt, SentimentToneResult)

        full_email_text = f"{subject or ''} {sender_email or ''} {plain_text_body or ''}"
        sentiment_evidence, _, _, _ = self.validate_evidence(
            raw_result.sentiment_evidence, full_email_text
        )
        tone_evidence, _, _, _ = self.validate_evidence(
            raw_result.tone_evidence, full_email_text
        )

        return SentimentToneResult(
            sentiment=raw_result.sentiment,
            tone=raw_result.tone,
            sentiment_confidence=raw_result.sentiment_confidence,
            tone_confidence=raw_result.tone_confidence,
            sentiment_evidence=sentiment_evidence,
            tone_evidence=tone_evidence,
        )

