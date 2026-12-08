"""Unit tests for IntentService (mocked LLM)."""

from unittest.mock import MagicMock

from app.ai.config import MAX_CONTEXT_TOKENS
from app.ai.services.intent import IntentService


class TestIntentService:
    def setup_method(self):
        self.svc = IntentService()

    def test_analyze_intent(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"primary": "requesting action", "secondary": ["requesting information"], "confidence": 0.91, "evidence": {"requesting action": "Please review by Friday", "requesting information": "What is the budget?"}}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Review needed",
            sender_email="colleague@example.com",
            plain_text_body="Please review the report by Friday. What is the budget for Q3?",
        )
        assert result.primary == "requesting action"
        assert "requesting information" in result.secondary
        assert result.confidence == 0.91

    def test_intent_other(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"primary": "other", "secondary": [], "confidence": 0.4, "evidence": {}}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="FYI",
            sender_email="a@b.com",
            plain_text_body="Just sharing this article.",
        )
        assert result.primary == "other"
        assert len(result.secondary) == 0

    def test_max_context_tokens_positive(self):
        assert MAX_CONTEXT_TOKENS > 0
