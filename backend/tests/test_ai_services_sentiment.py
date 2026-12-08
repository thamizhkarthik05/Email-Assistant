"""Unit tests for SentimentToneService (mocked LLM)."""

from unittest.mock import MagicMock

from app.ai.config import MAX_CONTEXT_TOKENS
from app.ai.services.sentiment import SentimentToneService


class TestSentimentToneService:
    def setup_method(self):
        self.svc = SentimentToneService()

    def test_analyze_sentiment(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"sentiment": "positive", "tone": "appreciative", "sentiment_confidence": 0.9, "tone_confidence": 0.8, "sentiment_evidence": "Thank you", "tone_evidence": "Thank you"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Thanks",
            sender_email="colleague@example.com",
            plain_text_body="Thank you for your help.",
        )
        assert result.sentiment == "positive"
        assert result.tone == "appreciative"
        assert result.uncertain is False

    def test_uncertain_sentiment(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"sentiment": "neutral", "tone": "informal", "sentiment_confidence": 0.3, "tone_confidence": 0.2, "sentiment_evidence": "ok", "tone_evidence": "hey"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Hi",
            sender_email="a@b.com",
            plain_text_body="Hey",
        )
        assert result.uncertain is True

    def test_max_context_tokens_positive(self):
        assert MAX_CONTEXT_TOKENS > 0
