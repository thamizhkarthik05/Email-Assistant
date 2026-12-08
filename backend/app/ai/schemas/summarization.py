"""Pydantic schema for email summarization results."""

from typing import List, Optional

from pydantic import BaseModel, Field


class SummaryResult(BaseModel):
    """Result of email summarization.

    Provides short, detailed, and key-points summaries. model_confidence
    is an LLM self-assessment — not a statistically reliable accuracy
    measurement.
    """

    short: Optional[str] = Field(
        None, description="1-2 sentence short summary"
    )
    detailed: Optional[str] = Field(
        None, description="3-5 sentence detailed summary"
    )
    key_points: Optional[List[str]] = Field(
        None, description="Up to 5 key bullet points"
    )
    disclaimer: str = Field(
        default=(
            "Some facts are inferred from context; explicitly stated facts "
            "take priority; missing deadlines/people are represented as null."
        ),
        description="Caveats about summary reliability",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "short": "Project deadline moved to Friday.",
                "detailed": "The team confirmed the project deadline has shifted from Thursday to Friday due to resource constraints.",
                "key_points": ["Deadline changed to Friday", "Reason: resource constraints"],
                "disclaimer": "Some facts are inferred from context",
            }
        }
    }

