"""Unit tests for PriorityService (mocked LLM)."""

from unittest.mock import MagicMock

from app.ai.config import MAX_CONTEXT_TOKENS
from app.ai.services.priority import PriorityService


class TestPriorityService:
    def setup_method(self):
        self.svc = PriorityService()

    def test_analyze_high_priority(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"level": "high", "confidence": 0.88, "evidence": "Reply by Friday", "explanation": "Explicit deadline"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Urgent",
            sender_email="boss@example.com",
            plain_text_body="Please reply by Friday",
        )
        assert result.level == "high"
        assert result.confidence == 0.88
        assert result.evidence == "Reply by Friday"

    def test_analyze_unknown_priority(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"level": "unknown", "confidence": 0.2, "evidence": "", "explanation": "No context"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Hello",
            sender_email="a@b.com",
            plain_text_body="Just saying hi",
        )
        assert result.level == "unknown"

    def test_evidence_validation(self):
        evidence, match_type, score, status = self.svc.validate_evidence(
            "Reply by Friday", "Reply by Friday"
        )
        assert match_type == "exact"
        assert score == 1.0
        assert status == "pass"

    def test_max_context_tokens_positive(self):
        assert MAX_CONTEXT_TOKENS > 0
