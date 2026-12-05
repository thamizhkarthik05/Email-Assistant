"""Pydantic schemas for email account configuration and connection status.

Password fields are accepted on input but are never included on output
schemas and are never logged or returned to the frontend.
"""

import re
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

_EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ProviderInfo(BaseModel):
    """Non-sensitive provider metadata returned to the frontend."""

    name: str
    display_name: str
    imap_host: str
    imap_port: int
    imap_security: str
    smtp_host: str
    smtp_port: int
    smtp_security: str
    requires_app_password: bool
    notes: Optional[str] = None


class EmailAccountConfigureRequest(BaseModel):
    """Request to configure an email account.

    The password is accepted on input but is held in memory only and is
    never echoed back in any response.
    """

    provider: str = Field(
        ...,
        min_length=1,
        description="Provider key (gmail, outlook, yahoo, custom)",
    )
    email_address: str = Field(..., min_length=1)
    imap_host: Optional[str] = Field(
        None, description="IMAP hostname (required for custom provider)"
    )
    imap_port: Optional[int] = Field(None, ge=1, le=65535)
    imap_security: Optional[str] = Field(
        None, description="IMAP security mode: SSL or STARTTLS"
    )
    smtp_host: Optional[str] = Field(
        None, description="SMTP hostname (required for custom provider)"
    )
    smtp_port: Optional[int] = Field(None, ge=1, le=65535)
    smtp_security: Optional[str] = Field(
        None, description="SMTP security mode: SSL or STARTTLS"
    )
    username: Optional[str] = Field(
        None, description="IMAP/SMTP username (defaults to email address)"
    )
    password: Optional[str] = Field(
        None, min_length=1, description="Account password or app password"
    )

    @field_validator("provider")
    @classmethod
    def _normalize_provider(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("email_address")
    @classmethod
    def _validate_email_address(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL_REGEX.match(value):
            raise ValueError("Invalid email address format.")
        return value

    @field_validator("imap_security", "smtp_security", mode="before")
    @classmethod
    def _normalize_security(cls, value):
        if value is None:
            return value
        value = value.strip().upper()
        if value not in ("SSL", "STARTTLS"):
            raise ValueError("Security mode must be 'SSL' or 'STARTTLS'.")
        return value


class EmailAccountConfigureResponse(BaseModel):
    """Response to account configuration. Never contains credentials."""

    provider: str
    email_address: str
    imap_configured: bool
    smtp_configured: bool
    message: str


class EmailConnectionStatus(BaseModel):
    """Current email account connection status (no credentials)."""

    configured: bool = False
    email_address: Optional[str] = None
    provider: Optional[str] = None
    imap_connected: bool = False
    smtp_connected: bool = False
    imap_reachable: bool = False
    smtp_reachable: bool = False
    last_error: Optional[str] = None


class DisconnectResponse(BaseModel):
    disconnected: bool
    message: str
