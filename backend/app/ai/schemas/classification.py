"""Pydantic schema for email classification results."""

from typing import Literal

from pydantic import BaseModel, Field


class ClassificationResult(BaseModel):
    """Result of email classification.

    Categories: Primary, Social, Promotions, Updates, Forums, Spam-like,
    or Unknown (when confidence is insufficient).
    """

    category: Literal[
        "primary", "social", "promotions", "updates", "forums", "spam-like", "unknown"
    ] = Field(
        ...,
        description="Predicted email category",
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence score between 0 and 1"
    )
    evidence: str = Field(
        ..., description="Exact quotation from the email supporting the category"
    )
    explanation: str = Field(
        ..., description="One-sentence rationale for the classification"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "category": "promotions",
                "confidence": 0.92,
                "evidence": "50% off all items this weekend only",
                "explanation": "Contains a promotional discount offer with limited-time language",
            }
        }
    }

