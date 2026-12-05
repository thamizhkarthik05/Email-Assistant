"""Unit tests for the email account service (Module 5).

All tests are mocked and deterministic. No network and no real credentials
are used. Assertions target the machine-readable ``code`` attribute rather
than the human-readable message.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.services.email.email_account_service import email_account_service
from app.services.email.email_exceptions import (
    EmailConfigurationError,
    IMAPConnectionError,
    InvalidHostnameError,
    MissingCredentialsError,
)
from app.schemas.email_account import EmailAccountConfigureRequest


def _reset_singleton():
    email_account_service.disconnect()


def _make_request(**overrides):
    data = dict(
        provider="gmail",
        email_address="User@Example.COM",
        password="app-secret-123",
    )
    data.update(overrides)
    return EmailAccountConfigureRequest(**data)


def test_configure_normalizes_email_and_provider():
    _reset_singleton()
    try:
        resp = email_account_service.configure(_make_request())
        assert resp.provider == "gmail"
        assert resp.email_address == "user@example.com"
        assert resp.imap_configured is True
        assert resp.smtp_configured is True
        assert "Configured" in resp.message or "configured" in resp.message
        assert "app-secret-123" not in resp.message
    finally:
        _reset_singleton()


def test_configure_custom_provider_requires_hosts():
    _reset_singleton()
    try:
        with pytest.raises(MissingCredentialsError) as exc_info:
            email_account_service.configure(_make_request(
                provider="custom",
                imap_host=None,
                smtp_host=None,
            ))
        assert exc_info.value.code == "missing_custom_hosts"
    finally:
        _reset_singleton()


def test_configure_custom_provider_rejects_invalid_hostname():
    _reset_singleton()
    try:
        with pytest.raises(InvalidHostnameError) as exc_info:
            email_account_service.configure(_make_request(
                provider="custom",
                imap_host="bad host with spaces",
                smtp_host="smtp.example.com",
            ))
        assert exc_info.value.code == "invalid_hostname"
    finally:
        _reset_singleton()


def test_configure_custom_provider_with_hosts_succeeds():
    _reset_singleton()
    try:
        resp = email_account_service.configure(_make_request(
            provider="custom",
            imap_host="imap.custom.example",
            imap_port=993,
            imap_security="SSL",
            smtp_host="smtp.custom.example",
            smtp_port=465,
            smtp_security="SSL",
            username="custom-user",
        ))
        assert resp.provider == "custom"
        assert resp.email_address == "user@example.com"
        assert resp.imap_configured is True
        assert resp.smtp_configured is True
    finally:
        _reset_singleton()


def test_configure_missing_password():
    _reset_singleton()
    try:
        with pytest.raises(MissingCredentialsError) as exc_info:
            email_account_service.configure(_make_request(password=None))
        assert exc_info.value.code == "missing_password"
    finally:
        _reset_singleton()


def test_configure_unsupported_provider():
    _reset_singleton()
    try:
        with pytest.raises(EmailConfigurationError) as exc_info:
            email_account_service.configure(_make_request(provider="not-a-provider"))
        assert exc_info.value.code == "unsupported_provider"
    finally:
        _reset_singleton()


def test_status_before_configuration():
    _reset_singleton()
    try:
        status = email_account_service.get_status()
        assert status.configured is False
        assert status.email_address is None
        assert status.imap_connected is False
        assert status.smtp_connected is False
    finally:
        _reset_singleton()


def test_test_imap_success_mocked():
    _reset_singleton()
    try:
        email_account_service.configure(_make_request())
        fake_imap = MagicMock()
        fake_imap.is_connected.return_value = True
        with patch("app.services.email.email_account_service.IMAPService", return_value=fake_imap):
            result = email_account_service.test_imap()
            assert result is True
            fake_imap.connect.assert_called_once()
            # Status reflects the live connection while it is open.
            status = email_account_service.get_status()
            assert status.imap_connected is True
    finally:
        _reset_singleton()


def test_test_imap_failure_records_error():
    _reset_singleton()
    try:
        email_account_service.configure(_make_request())
        fake_imap = MagicMock()
        fake_imap.connect.side_effect = IMAPConnectionError("boom", code="imap_connection_failed")
        with patch("app.services.email.email_account_service.IMAPService", return_value=fake_imap):
            with pytest.raises(IMAPConnectionError) as exc_info:
                email_account_service.test_imap()
            assert exc_info.value.code == "imap_connection_failed"
        status = email_account_service.get_status()
        assert status.last_error == "boom"
        assert status.imap_connected is False
    finally:
        _reset_singleton()


def test_test_imap_not_configured():
    _reset_singleton()
    try:
        with pytest.raises(MissingCredentialsError) as exc_info:
            email_account_service.test_imap()
        assert exc_info.value.code == "not_configured"
    finally:
        _reset_singleton()


def test_test_smtp_success_mocked():
    _reset_singleton()
    try:
        email_account_service.configure(_make_request())
        fake_smtp = MagicMock()
        fake_smtp.is_authenticated.return_value = True
        with patch("app.services.email.email_account_service.SMTPService", return_value=fake_smtp):
            result = email_account_service.test_smtp()
            assert result is True
            fake_smtp.test_connection.assert_called_once()
            status = email_account_service.get_status()
            assert status.smtp_connected is True
    finally:
        _reset_singleton()


def test_disconnect_clears_credentials():
    _reset_singleton()
    try:
        email_account_service.configure(_make_request())
        fake_imap = MagicMock()
        fake_smtp = MagicMock()
        email_account_service._imap_service = fake_imap
        email_account_service._smtp_service = fake_smtp
        resp = email_account_service.disconnect()
        assert resp.disconnected is True
        fake_imap.disconnect.assert_called_once()
        fake_smtp.disconnect.assert_called_once()
        status = email_account_service.get_status()
        assert status.configured is False
        assert status.email_address is None
    finally:
        _reset_singleton()


def test_list_folders_requires_connected_imap():
    _reset_singleton()
    try:
        email_account_service.configure(_make_request())
        fake_imap = MagicMock()
        fake_imap.is_connected.return_value = False
        email_account_service._imap_service = fake_imap
        with pytest.raises(IMAPConnectionError) as exc_info:
            email_account_service.list_folders()
        assert exc_info.value.code == "not_connected"
    finally:
        _reset_singleton()


def test_password_never_returned_in_status():
    _reset_singleton()
    try:
        email_account_service.configure(_make_request())
        status_dict = email_account_service.get_status().model_dump()
        assert "password" not in status_dict
        assert "app-secret-123" not in str(status_dict)
    finally:
        _reset_singleton()
