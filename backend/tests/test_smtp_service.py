"""Unit tests for the SMTP service (Module 4).

All tests are mocked and deterministic. No network, no real credentials,
and no email is ever sent. Assertions target the machine-readable
``code`` attribute rather than the human-readable message.
"""

import socket
import ssl
from unittest.mock import MagicMock, patch

import pytest

import smtplib

from app.services.email.email_exceptions import (
    ConnectionTimeoutError,
    DNSResolutionError,
    EmailAuthenticationError,
    SMTPConnectionError,
    TLSConnectionError,
)
from app.services.email.smtp_service import SMTPService


def _make_smtp_mock(*, use_ssl):
    if use_ssl:
        return MagicMock(spec=smtplib.SMTP_SSL)
    return MagicMock(spec=smtplib.SMTP)


def _assert_code(exc_info, expected_code):
    assert exc_info.value.code == expected_code


def test_connect_ssl_success():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL", return_value=_make_smtp_mock(use_ssl=True)) as ctor:
        svc = SMTPService(
            email_address="user@gmail.com",
            password="app-secret",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        svc.connect()
        assert svc.is_connected() is True
        ctor.assert_called_once_with("smtp.gmail.com", 465, timeout=30)


def test_connect_starttls_success():
    with patch("app.services.email.smtp_service.smtplib.SMTP", return_value=_make_smtp_mock(use_ssl=False)) as ctor:
        svc = SMTPService(
            email_address="user@outlook.com",
            password="app-secret",
            smtp_host="smtp.office365.com",
            smtp_port=587,
            smtp_security="STARTTLS",
        )
        svc.connect()
        assert svc.is_connected() is True
        ctor.assert_called_once_with("smtp.office365.com", 587, timeout=30)
        svc._smtp.starttls.assert_called_once()  # type: ignore[attr-defined]


def test_connect_dns_failure():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL") as ctor:
        ctor.side_effect = socket.gaierror("Name does not resolve")
        svc = SMTPService(
            email_address="user@gmail.com",
            password="app-secret",
            smtp_host="does.not.exist",
            smtp_port=465,
            smtp_security="SSL",
        )
        with pytest.raises(DNSResolutionError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "dns_resolution_failed")
        assert svc.is_connected() is False


def test_connect_tls_failure():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL") as ctor:
        ctor.side_effect = ssl.SSLError("certificate verify failed")
        svc = SMTPService(
            email_address="user@gmail.com",
            password="app-secret",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        with pytest.raises(TLSConnectionError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "tls_failed")


def test_connect_timeout():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL") as ctor:
        ctor.side_effect = socket.timeout("timed out")
        svc = SMTPService(
            email_address="user@gmail.com",
            password="app-secret",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        with pytest.raises(ConnectionTimeoutError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "connection_timeout")


def test_authenticate_success():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL", return_value=_make_smtp_mock(use_ssl=True)):
        svc = SMTPService(
            email_address="user@gmail.com",
            password="app-secret",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        svc.connect()
        svc.authenticate()
        assert svc.is_authenticated() is True
        svc._smtp.login.assert_called_once_with("user@gmail.com", "app-secret")  # type: ignore[attr-defined]


def test_authenticate_failure():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL", return_value=_make_smtp_mock(use_ssl=True)) as ctor:
        ctor.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, "credentials invalid")
        svc = SMTPService(
            email_address="user@gmail.com",
            password="wrong",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        svc.connect()
        with pytest.raises(EmailAuthenticationError) as exc_info:
            svc.authenticate()
        _assert_code(exc_info, "authentication_failed")
        assert svc.is_authenticated() is False


def test_authenticate_not_connected():
    svc = SMTPService(
        email_address="user@gmail.com",
        password="app-secret",
        smtp_host="smtp.gmail.com",
        smtp_port=465,
        smtp_security="SSL",
    )
    with pytest.raises(SMTPConnectionError) as exc_info:
        svc.authenticate()
    _assert_code(exc_info, "not_connected")


def test_test_connection_noop_only():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL", return_value=_make_smtp_mock(use_ssl=True)) as ctor:
        svc = SMTPService(
            email_address="user@gmail.com",
            password="app-secret",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        svc.test_connection()
        assert svc.is_authenticated() is True
        svc._smtp.noop.assert_called_once()  # type: ignore[attr-defined]


def test_test_connection_sends_no_email():
    """Assert no sendmail/send_message is invoked during a connectivity test."""
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL", return_value=_make_smtp_mock(use_ssl=True)):
        svc = SMTPService(
            email_address="user@gmail.com",
            password="app-secret",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        svc.test_connection()
        sendmail_calls = getattr(svc._smtp, "sendmail", None)
        send_message_calls = getattr(svc._smtp, "send_message", None)
        assert (sendmail_calls is None or sendmail_calls.call_count == 0)
        assert (send_message_calls is None or send_message_calls.call_count == 0)


def test_disconnect_when_not_connected():
    svc = SMTPService(
        email_address="user@gmail.com",
        password="app-secret",
        smtp_host="smtp.gmail.com",
        smtp_port=465,
        smtp_security="SSL",
    )
    svc.disconnect()
    assert svc.is_connected() is False
    assert svc.is_authenticated() is False


def test_password_not_leaked_in_exception():
    with patch("app.services.email.smtp_service.smtplib.SMTP_SSL") as ctor:
        ctor.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, "credentials invalid")
        svc = SMTPService(
            email_address="user@gmail.com",
            password="super-secret-app-password",
            smtp_host="smtp.gmail.com",
            smtp_port=465,
            smtp_security="SSL",
        )
        svc.connect()
        with pytest.raises(EmailAuthenticationError) as exc_info:
            svc.authenticate()
        payload = exc_info.value.to_dict()
        assert "super-secret-app-password" not in str(payload)
        assert "password" not in (payload.get("details") or {})
