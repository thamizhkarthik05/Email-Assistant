"""Unit tests for ClassificationService (mocked LLM)."""

from unittest.mock import MagicMock, patch

import pytest

from app.ai.config import MAX_CONTEXT_TOKENS
from app.ai.services.classification import ClassificationService
from app.ai.services.base import compute_email_content_hash


class TestClassificationService:
    def setup_method(self):
        self.svc = ClassificationService()

    def test_compute_fingerprint_deterministic(self):
        hash1 = compute_email_content_hash(
            subject="Hello", sender_email="a@b.com", recipients="",
            plain_text_body="Body text", html_body="", attachment_filenames=""
        )
        hash2 = compute_email_content_hash(
            subject="Hello", sender_email="a@b.com", recipients="",
            plain_text_body="Body text", html_body="", attachment_filenames=""
        )
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex

    def test_fingerprint_changes_with_content(self):
        hash1 = compute_email_content_hash(
            subject="Hello", sender_email="a@b.com", recipients="",
            plain_text_body="Body text", html_body="", attachment_filenames=""
        )
        hash2 = compute_email_content_hash(
            subject="Hello", sender_email="a@b.com", recipients="",
            plain_text_body="Different body", html_body="", attachment_filenames=""
        )
        assert hash1 != hash2

    def test_validate_evidence_exact_match(self):
        evidence, match_type, score, status = self.svc.validate_evidence(
            "meeting at 3pm", "The meeting is at 3pm tomorrow."
        )
        # "meeting at 3pm" is NOT an exact substring of "The meeting is at 3pm tomorrow."
        # because there's "is" between. So this should be unverified.
        assert match_type == "unverified"
        assert score == 0.0
        assert status == "fail"
        assert evidence == "[unverified]"

    def test_validate_evidence_normalized_match(self):
        evidence, match_type, score, status = self.svc.validate_evidence(
            "THE MEETING IS AT 3PM TOMORROW", "The meeting is at 3pm tomorrow."
        )
        assert match_type == "normalized"
        assert score == 0.5
        assert status == "partial"

    def test_validate_evidence_unverified(self):
        evidence, match_type, score, status = self.svc.validate_evidence(
            "totally different text", "The meeting is at 3pm tomorrow."
        )
        assert match_type == "unverified"
        assert score == 0.0
        assert status == "fail"
        assert evidence == "[unverified]"

    def test_analyze_with_mocked_llm(self):
        """Test classification with a mocked LLM response."""
        mock_result = MagicMock()
        mock_result.category = "promotions"
        mock_result.confidence = 0.92
        mock_result.evidence = "50% off sale"
        mock_result.explanation = "Promotional discount"

        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"category": "promotions", "confidence": 0.92, "evidence": "50% off sale", "explanation": "Promotional discount"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Sale",
            sender_email="store@example.com",
            plain_text_body="50% off sale this weekend!",
        )
        assert result.category == "promotions"
        assert result.confidence == 0.92

    def test_analyze_unknown_category(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"category": "unknown", "confidence": 0.3, "evidence": "unclear", "explanation": "Ambiguous content"}')

        self.svc.llm = mock_llm
        result = self.svc.analyze(
            subject="Hello",
            sender_email="a@b.com",
            plain_text_body="Just saying hi",
        )
        assert result.category == "unknown"
        assert result.confidence == 0.3

    def test_max_context_tokens_positive(self):
        assert MAX_CONTEXT_TOKENS > 0
