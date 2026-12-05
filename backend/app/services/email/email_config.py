"""Email provider configuration and validation.

Defines supported email providers (Gmail, Outlook/Microsoft 365, Yahoo,
and custom IMAP/SMTP providers) together with their default connection
settings. Passwords are never hardcoded here.

IMPORTANT: Provider hostnames and ports are defaults only. Provider
requirements can change, and a correct hostname does not guarantee that
authentication will succeed. Always verify against official provider
documentation before relying on these values in production.
"""

from dataclasses import dataclass
from typing import Dict, Optional

from app.services.email.email_exceptions import EmailConfigurationError


@dataclass(frozen=True)
class IMAPSettings:
    host: str
    port: int
    security: str  # "SSL" or "STARTTLS"


@dataclass(frozen=True)
class SMTPSettings:
    host: str
    port: int
    security: str  # "SSL" or "STARTTLS"


@dataclass(frozen=True)
class EmailProviderConfig:
    name: str
    display_name: str
    imap: IMAPSettings
    smtp: SMTPSettings
    requires_app_password: bool = False
    notes: Optional[str] = None


# Built-in provider configurations. Defaults only; verify against official docs.
PROVIDERS: Dict[str, EmailProviderConfig] = {
    "gmail": EmailProviderConfig(
        name="gmail",
        display_name="Gmail",
        imap=IMAPSettings(host="imap.gmail.com", port=993, security="SSL"),
        smtp=SMTPSettings(host="smtp.gmail.com", port=465, security="SSL"),
        requires_app_password=True,
        notes=(
            "Gmail typically requires an App Password when two-step verification "
            "is enabled. IMAP access must be enabled in account settings. A normal "
            "Google password will not always work."
        ),
    ),
    "outlook": EmailProviderConfig(
        name="outlook",
        display_name="Outlook / Microsoft 365",
        imap=IMAPSettings(host="outlook.office365.com", port=993, security="SSL"),
        smtp=SMTPSettings(host="smtp.office365.com", port=587, security="STARTTLS"),
        requires_app_password=False,
        notes=(
            "Authentication availability depends on Microsoft account policies. "
            "Modern authentication (OAuth2) may be required for some tenants."
        ),
    ),
    "yahoo": EmailProviderConfig(
        name="yahoo",
        display_name="Yahoo Mail",
        imap=IMAPSettings(host="imap.mail.yahoo.com", port=993, security="SSL"),
        smtp=SMTPSettings(host="smtp.mail.yahoo.com", port=465, security="SSL"),
        requires_app_password=True,
        notes=(
            "Yahoo typically requires an App Password. IMAP/SMTP access must be "
            "enabled in account security settings."
        ),
    ),
    "custom": EmailProviderConfig(
        name="custom",
        display_name="Custom IMAP/SMTP Provider",
        imap=IMAPSettings(host="", port=993, security="SSL"),
        smtp=SMTPSettings(host="", port=465, security="SSL"),
        requires_app_password=False,
        notes="Provide your own IMAP and SMTP hostnames and ports.",
    ),
}


def get_provider_config(provider_name: str) -> EmailProviderConfig:
    """Return the configuration for a supported provider by name.

    Lookup is case-insensitive. Raises :class:`EmailConfigurationError`
    for unknown providers.
    """
    key = provider_name.strip().lower()
    if key not in PROVIDERS:
        raise EmailConfigurationError(
            f"Unsupported email provider: {provider_name}",
            code="unsupported_provider",
            details={"provider": provider_name, "supported": sorted(PROVIDERS.keys())},
        )
    return PROVIDERS[key]


def list_providers() -> list[dict]:
    """Return non-sensitive provider metadata for API consumers.

    Passwords and credentials are never included.
    """
    return [
        {
            "name": cfg.name,
            "display_name": cfg.display_name,
            "imap_host": cfg.imap.host,
            "imap_port": cfg.imap.port,
            "imap_security": cfg.imap.security,
            "smtp_host": cfg.smtp.host,
            "smtp_port": cfg.smtp.port,
            "smtp_security": cfg.smtp.security,
            "requires_app_password": cfg.requires_app_password,
            "notes": cfg.notes,
        }
        for cfg in PROVIDERS.values()
    ]
