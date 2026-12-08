"""Pydantic schema for email intent extraction results."""

from typing import List, Literal

from pydantic import BaseModel, Field


class IntentResult(BaseModel):
    """Result of email intent extraction.

    Supports a primary intent plus up to two secondary intents.
    Evidence is provided per intent as exact quotations.
    """

    primary: Literal[
        "requesting information",
        "requesting action",
        "providing information",
        "scheduling",
        "confirming",
        "invitation",
        "complaint",
        "follow-up",
        "approval",
        "status update",
        "other",
    ] = Field(..., description="Primary intent of the email")
    secondary: List[
        Literal[
            "requesting information",
            "requesting action",
            "providing information",
            "scheduling",
            "confirming",
            "invitation",
            "complaint",
            "follow-up",
            "approval",
            "status update",
            "other",
        ]
    ] = Field(
        default_factory=list,
        description="Secondary intents (up to 2)",
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence in primary intent"
    )
    evidence: dict = Field(
        ...,
        description="Mapping of intent name to exact quoted evidence from the email",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "primary": "requesting action",
                "secondary": ["requesting information"],
                "confidence": 0.91,
                "evidence": {
                    "requesting action": "Please review the attached report by Wednesday",
                    "requesting information": "What is the budget for Q3?",
                },
            }
        }
    }

