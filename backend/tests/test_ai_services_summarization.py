"""Unit tests for SummarizationService (mocked LLM)."""

from unittest.mock import MagicMock

from app.ai.config import MAX_CONTEXT_TOKENS
from app.ai.services.summarization import SummarizationService


class TestSummarizationService:
    def setup_method(self):
        self.svc = SummarizationService()

    def test_analyze_summarization(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"short": "Project updated.", "detailed": "The project deadline moved to Friday due to resource constraints.", "key_points": ["Deadline moved", "Resource constraints"], "disclaimer": "Summary based on available content"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Project update",
            sender_email="pm@example.com",
            plain_text_body="The project deadline has moved to Friday due to resource constraints.",
        )
        assert result.short == "Project updated."
        assert len(result.key_points) == 2

    def test_truncation_disclaimer(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"short": "Short.", "detailed": "Detailed.", "key_points": ["P1"], "disclaimer": "Summary based on available content"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Test",
            sender_email="a@b.com",
            plain_text_body="x " * 5000,  # Very long body
        )
        assert "truncated" in result.disclaimer.lower()

    def test_max_context_tokens_positive(self):
        assert MAX_CONTEXT_TOKENS > 0

