"""Unit tests for AI intelligence Pydantic schemas (Phase 4)."""

import pytest

from app.ai.schemas.action_items import ActionItem, ActionItemsResult
from app.ai.schemas.classification import ClassificationResult
from app.ai.schemas.intent import IntentResult
from app.ai.schemas.priority import PriorityResult
from app.ai.schemas.sentiment import SentimentToneResult
from app.ai.schemas.summarization import SummaryResult
from pydantic import ValidationError


# ------------------------------------------------------------------
# Classification schema
# ------------------------------------------------------------------
def test_classification_result_valid():
    c = ClassificationResult(
        category="primary",
        confidence=0.95,
        evidence="Meeting at 3pm tomorrow",
        explanation="Direct personal communication",
    )
    assert c.category == "primary"
    assert c.confidence == 0.95
    assert 0.0 <= c.confidence <= 1.0


def test_classification_rejects_confidence_out_of_range():
    with pytest.raises(ValidationError):
        ClassificationResult(
            category="primary",
            confidence=1.5,
            evidence="x",
            explanation="y",
        )


def test_classification_all_categories():
    for cat in ["primary", "social", "promotions", "updates", "forums", "spam-like", "unknown"]:
        c = ClassificationResult(category=cat, confidence=0.5, evidence="x", explanation="y")
        assert c.category == cat


# ------------------------------------------------------------------
# Priority schema
# ------------------------------------------------------------------
def test_priority_result_valid():
    p = PriorityResult(
        level="high",
        confidence=0.8,
        evidence="Reply by Friday",
        explanation="Explicit deadline",
    )
    assert p.level == "high"
    assert 0.0 <= p.confidence <= 1.0


def test_priority_all_levels():
    for level in ["critical", "high", "medium", "low", "unknown"]:
        p = PriorityResult(level=level, confidence=0.5, evidence="x", explanation="y")
        assert p.level == level


# ------------------------------------------------------------------
# Summary schema
# ------------------------------------------------------------------
def test_summary_result_valid():
    s = SummaryResult(
        short="Short summary.",
        detailed="Detailed summary here.",
        key_points=["Point 1", "Point 2"],
        disclaimer="Some facts inferred.",
    )
    assert s.short == "Short summary."
    assert len(s.key_points) == 2


def test_summary_result_empty():
    s = SummaryResult()
    assert s.short is None
    assert s.detailed is None
    assert s.key_points is None


# ------------------------------------------------------------------
# Intent schema
# ------------------------------------------------------------------
def test_intent_result_valid():
    i = IntentResult(
        primary="requesting action",
        secondary=["requesting information"],
        confidence=0.9,
        evidence={"requesting action": "Please review by Friday"},
    )
    assert i.primary == "requesting action"
    assert len(i.secondary) == 1


def test_intent_all_primary_values():
    for val in [
        "requesting information", "requesting action", "providing information",
        "scheduling", "confirming", "invitation", "complaint", "follow-up",
        "approval", "status update", "other",
    ]:
        i = IntentResult(primary=val, confidence=0.5, evidence={})
        assert i.primary == val


# ------------------------------------------------------------------
# Action items schema
# ------------------------------------------------------------------
def test_action_item_valid():
    a = ActionItem(
        description="Review report",
        responsible="alice@example.com",
        deadline="Friday",
        priority="high",
        request_type="requested",
        evidence="Please review by Friday",
    )
    assert a.description == "Review report"
    assert a.responsible == "alice@example.com"


def test_action_item_null_fields():
    a = ActionItem(
        description="Do something",
        responsible=None,
        deadline=None,
        priority="medium",
        request_type="suggested",
        evidence="Maybe do this",
    )
    assert a.responsible is None
    assert a.deadline is None


def test_action_items_result_empty():
    r = ActionItemsResult()
    assert r.items == []
    assert r.has_multiple is False


# ------------------------------------------------------------------
# Sentiment/Tone schema
# ------------------------------------------------------------------
def test_sentiment_tone_result_valid():
    s = SentimentToneResult(
        sentiment="positive",
        tone="appreciative",
        sentiment_confidence=0.9,
        tone_confidence=0.8,
        sentiment_evidence="Thank you",
        tone_evidence="Thank you",
    )
    assert s.sentiment == "positive"
    assert s.tone == "appreciative"
    assert s.uncertain is False


def test_sentiment_tone_uncertain():
    s = SentimentToneResult(
        sentiment="neutral",
        tone="informal",
        sentiment_confidence=0.3,
        tone_confidence=0.2,
        sentiment_evidence="x",
        tone_evidence="y",
    )
    assert s.uncertain is True


# ------------------------------------------------------------------
# Summary schema confidence disclaimer
# ------------------------------------------------------------------
def test_summary_has_disclaimer():
    s = SummaryResult(short="x")
    assert "inferred" in s.disclaimer.lower() or "null" in s.disclaimer.lower()
