"""Base repository class for AI intelligence persistence."""

from typing import Optional

from sqlalchemy.orm import Session


class BaseAIRepository:
    """Base class for AI intelligence repositories."""

    def __init__(self) -> None:
        pass
