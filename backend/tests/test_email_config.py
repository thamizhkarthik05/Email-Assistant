"""Unit tests for email provider configuration (Module 1).

These are pure unit tests: no network, no real credentials, no live services.
"""

import pytest

from app.services.email.email_config import (
    EmailProviderConfig,
    get_provider_config,
    list_providers,
    PROVIDERS,
)
from app.services.email.email_exceptions import EmailConfigurationError


def test_list_providers_returns_non_sensitive_metadata():
    providers = list_providers()
    assert len(providers) == 4
    names = {p["name"] for p in providers}
    assert names == {"gmail", "outlook", "yahoo", "custom"}
    # No passwords or secrets exposed to API consumers.
    for p in providers:
        assert "password" not in p
        assert "credential" not in p
        assert "secret" not in p


def test_gmail_defaults():
    cfg = get_provider_config("gmail")
    assert cfg.name == "gmail"
    assert cfg.imap.host == "imap.gmail.com"
    assert cfg.imap.port == 993
    assert cfg.imap.security == "SSL"
    assert cfg.smtp.host == "smtp.gmail.com"
    assert cfg.smtp.port == 465
    assert cfg.requires_app_password is True
    assert "App Password" in (cfg.notes or "")


def test_outlook_defaults():
    cfg = get_provider_config("outlook")
    assert cfg.imap.host == "outlook.office365.com"
    assert cfg.smtp.host == "smtp.office365.com"
    assert cfg.smtp.security == "STARTTLS"


def test_yahoo_defaults():
    cfg = get_provider_config("yahoo")
    assert cfg.imap.host == "imap.mail.yahoo.com"
    assert cfg.smtp.host == "smtp.mail.yahoo.com"


def test_custom_provider_blank_defaults():
    cfg = get_provider_config("custom")
    assert cfg.imap.host == ""
    assert cfg.smtp.host == ""


def test_unsupported_provider_raises():
    with pytest.raises(EmailConfigurationError, match="Unsupported email provider"):
        get_provider_config("not-a-real-provider")


def test_provider_case_insensitive():
    cfg = get_provider_config("GMAIL")
    assert cfg.name == "gmail"


def test_providers_registry_non_empty():
    assert len(PROVIDERS) >= 4
    for name, cfg in PROVIDERS.items():
        assert isinstance(cfg, EmailProviderConfig)
        assert cfg.name == name
