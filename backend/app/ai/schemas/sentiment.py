"""Pydantic schema for email sentiment and tone analysis results."""

from typing import Literal

from pydantic import BaseModel, Field


class SentimentToneResult(BaseModel):
    """Result of email sentiment and tone analysis.

    Sentiment and tone are separate outputs. Confidence scores are LLM
    self-assessments between 0 and 1.
    """

    sentiment: Literal["positive", "neutral", "negative"] = Field(
        ..., description="Overall sentiment of the email"
    )
    tone: Literal[
        "formal", "informal", "urgent", "frustrated", "appreciative", "concerned"
    ] = Field(..., description="Primary tone of the email")
    sentiment_confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence in sentiment classification"
    )
    tone_confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence in tone classification"
    )
    sentiment_evidence: str = Field(
        ..., description="Exact quotation supporting the sentiment"
    )
    tone_evidence: str = Field(
        ..., description="Exact quotation supporting the tone"
    )

    @property
    def uncertain(self) -> bool:
        """True when both confidence scores are low (insufficient evidence)."""
        return self.sentiment_confidence < 0.5 and self.tone_confidence < 0.5

    model_config = {
        "json_schema_extra": {
            "example": {
                "sentiment": "positive",
                "tone": "appreciative",
                "sentiment_confidence": 0.87,
                "tone_confidence": 0.79,
                "sentiment_evidence": "Thank you for your hard work on this",
                "tone_evidence": "Thank you for your hard work on this",
            }
        }
    }

