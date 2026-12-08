"""Email action-item extraction service."""

from typing import Any, Dict, List

from app.ai.config import ai_settings, MAX_CONTEXT_TOKENS, OUTPUT_SCHEMA_VERSION
from app.ai.prompts.actions import (
    PROMPT_VERSION as PROMPT_VERSION_ACT,
    build_prompt as build_actions_prompt,
)
from app.ai.schemas.action_items import ActionItem, ActionItemsResult
from app.ai.services.base import BaseAIService, compute_email_content_hash, truncate_text


class ActionsService(BaseAIService):
    """Extracts actionable tasks from emails."""

    _schema_class = ActionItemsResult

    def __init__(self, settings=None) -> None:
        super().__init__(
            analysis_type="actions",
            prompt_version=PROMPT_VERSION_ACT,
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
    ) -> ActionItemsResult:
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
        prompt = build_actions_prompt(
            subject=subject,
            sender_email=sender_email,
            plain_text_body=truncated_body,
        )

        raw_result = self.analyze_with_retry(prompt, ActionItemsResult)

        full_email_text = f"{subject or ''} {sender_email or ''} {plain_text_body or ''}"

        # Validate evidence for each action item
        validated_items: List[ActionItem] = []
        for item in raw_result.items:
            evidence, _, _, _ = self.validate_evidence(item.evidence, full_email_text)
            validated_items.append(
                ActionItem(
                    description=item.description,
                    responsible=item.responsible,
                    deadline=item.deadline,
                    priority=item.priority,
                    request_type=item.request_type,
                    evidence=evidence,
                )
            )

        return ActionItemsResult(
            items=validated_items,
            has_multiple=raw_result.has_multiple,
            disclaimer=raw_result.disclaimer,
        )

