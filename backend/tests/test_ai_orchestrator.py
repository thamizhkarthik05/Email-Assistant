"""Unit tests for IntelligenceOrchestrator (mocked LLM)."""

from unittest.mock import MagicMock

from app.ai.config import TOTAL_ANALYSIS_TIMEOUT
from app.ai.orchestrator import IntelligenceOrchestrator
from app.database.session import reset_engine_for_tests, session_scope
from app.database.models.email_model import ProcessedEmail


def _make_email_in_db(session):
    email = ProcessedEmail(
        account_id="test_account",
        mailbox="INBOX",
        uid="1",
        subject="Test Email",
        sender_email="sender@example.com",
        text_body="Hello, please review the attached report by Friday.",
        html_body=None,
        message_id="<1@example.com>",
    )
    session.add(email)
    session.flush()
    session.refresh(email)
    return email


class TestOrchestrator:
    def setup_method(self):
        self.orch = IntelligenceOrchestrator()

    def test_analyze_email_mocked(self):
        reset_engine_for_tests()
        with session_scope() as session:
            email = _make_email_in_db(session)

            # Mock all services
            for cap_type, svc in self.orch.services.items():
                mock_llm = MagicMock()
                if cap_type == "classification":
                    mock_llm.invoke.return_value = MagicMock(
                        content='{"category": "primary", "confidence": 0.9, "evidence": "review report", "explanation": "Direct request"}'
                    )
                elif cap_type == "priority":
                    mock_llm.invoke.return_value = MagicMock(
                        content='{"level": "high", "confidence": 0.8, "evidence": "by Friday", "explanation": "Deadline"}'
                    )
                elif cap_type == "summary":
                    mock_llm.invoke.return_value = MagicMock(
                        content='{"short": "Review report.", "detailed": "Review the report by Friday.", "key_points": ["Review report"], "disclaimer": "Summary based on content"}'
                    )
                elif cap_type == "intent":
                    mock_llm.invoke.return_value = MagicMock(
                        content='{"primary": "requesting action", "secondary": [], "confidence": 0.9, "evidence": {"requesting action": "review report by Friday"}}'
                    )
                elif cap_type == "actions":
                    mock_llm.invoke.return_value = MagicMock(
                        content='{"items": [{"description": "Review report", "responsible": null, "deadline": "Friday", "priority": "high", "request_type": "requested", "evidence": "review report by Friday"}], "has_multiple": false, "disclaimer": "Deadlines null if not stated"}'
                    )
                else:  # sentiment
                    mock_llm.invoke.return_value = MagicMock(
                        content='{"sentiment": "neutral", "tone": "formal", "sentiment_confidence": 0.7, "tone_confidence": 0.6, "sentiment_evidence": "review report", "tone_evidence": "review report"}'
                    )

                svc = self.orch.services[cap_type]
                svc.llm = mock_llm

            result = self.orch.analyze_email(email=email, session=session)

            assert result["email_id"] == email.id
            assert "classification" in result["results"]
            assert "priority" in result["results"]
            assert "summary" in result["results"]
            assert "intent" in result["results"]
            assert "actions" in result["results"]
            assert "sentiment" in result["results"]
            assert result["job_status"] == "complete"

    def test_analyze_email_empty(self):
        reset_engine_for_tests()
        with session_scope() as session:
            email = ProcessedEmail(
                id=2,
                account_id="acct",
                mailbox="INBOX",
                uid="2",
                subject="",
                sender_email="",
                text_body="",
            )
            session.add(email)
            session.flush()

            result = self.orch.analyze_email(email=email, session=session)
            assert result["email_id"] == email.id

    def test_tOTAL_ANALYSIS_TIMEOUT_is_positive(self):
        assert TOTAL_ANALYSIS_TIMEOUT > 0
