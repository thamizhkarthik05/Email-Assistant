"""Unit tests for ActionsService (mocked LLM)."""

from unittest.mock import MagicMock

from app.ai.config import MAX_CONTEXT_TOKENS
from app.ai.services.action_items import ActionsService


class TestActionsService:
    def setup_method(self):
        self.svc = ActionsService()

    def test_analyze_action_items(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"items": [{"description": "Review report", "responsible": "alice@example.com", "deadline": "Friday", "priority": "high", "request_type": "requested", "evidence": "Please review by Friday"}], "has_multiple": false, "disclaimer": "Deadlines not explicitly stated are null"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Review",
            sender_email="boss@example.com",
            plain_text_body="Please review the report by Friday.",
        )
        assert len(result.items) == 1
        assert result.items[0].description == "Review report"
        assert result.items[0].responsible == "alice@example.com"
        assert result.items[0].deadline == "Friday"

    def test_no_action_items(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"items": [], "has_multiple": false, "disclaimer": "No action items found"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="FYI",
            sender_email="a@b.com",
            plain_text_body="Just sharing information.",
        )
        assert len(result.items) == 0

    def test_max_context_tokens_positive(self):
        assert MAX_CONTEXT_TOKENS > 0
