"""Pydantic schema for email priority detection results."""

from typing import Literal

from pydantic import BaseModel, Field


class PriorityResult(BaseModel):
    """Result of email priority detection.

    Levels: Critical, High, Medium, Low, or Unknown.
    """

    level: Literal["critical", "high", "medium", "low", "unknown"] = Field(
        ...,
        description="Priority level for the email",
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence score between 0 and 1"
    )
    evidence: str = Field(
        ..., description="Exact quotation from the email supporting the priority"
    )
    explanation: str = Field(
        ..., description="One-sentence rationale for the priority level"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "level": "high",
                "confidence": 0.88,
                "evidence": "Please reply by end of day Friday",
                "explanation": "Explicit deadline with business-day timeframe",
            }
        }
    }

