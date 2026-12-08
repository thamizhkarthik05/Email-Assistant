"""Pydantic schema for email action-item extraction results."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ActionItem(BaseModel):
    """A single actionable task extracted from an email."""

    description: str = Field(
        ..., description="Task description extracted from the email"
    )
    responsible: Optional[str] = Field(
        None, description="Person responsible, only when explicitly stated"
    )
    deadline: Optional[str] = Field(
        None, description="Deadline expression, only when explicitly stated"
    )
    priority: Literal["critical", "high", "medium", "low"] = Field(
        ..., description="Inferred priority of the action item"
    )
    request_type: Literal["suggested", "requested", "optional"] = Field(
        ..., description="Whether the task is suggested, requested, or optional"
    )
    evidence: str = Field(
        ...,
        description="Exact quotation from the email supporting this action item",
    )


class ActionItemsResult(BaseModel):
    """Result of email action-item extraction."""

    items: List[ActionItem] = Field(
        default_factory=list,
        description="Extracted action items (may be empty)",
    )
    has_multiple: bool = Field(
        False, description="True when more than one action item is found"
    )
    disclaimer: str = Field(
        default=(
            "Deadlines not explicitly stated are represented as null. "
            "Suggested actions are distinguished from explicit requests. "
            "Do not assume every request is directed at the recipient."
        ),
        description="Caveats about action-item extraction reliability",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "items": [
                    {
                        "description": "Review the Q3 budget report",
                        "responsible": "alice@example.com",
                        "deadline": "Friday",
                        "priority": "high",
                        "request_type": "requested",
                        "evidence": "Please review the Q3 budget report by Friday",
                    }
                ],
                "has_multiple": False,
                "disclaimer": "Deadlines not explicitly stated are null",
            }
        }
    }

