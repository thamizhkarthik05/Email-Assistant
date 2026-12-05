"""Unit tests for the IMAP service (Module 3).

All tests are mocked and deterministic. No network and no real credentials
are used. Assertions target the machine-readable ``code`` attribute rather
than the human-readable message.
"""

import socket
import ssl
from unittest.mock import MagicMock, patch

import pytest

from app.services.email.email_exceptions import (
    ConnectionTimeoutError,
    DNSResolutionError,
    EmailAuthenticationError,
    IMAPConnectionError,
    MailboxUnavailableError,
    MessageNotFoundError,
    ProviderResponseError,
    TLSConnectionError,
)
from app.services.email.imap_service import IMAPService

try:  # imap-tools exceptions for constructing mock side effects
    from imap_tools.errors import ImapToolsError, MailboxLoginError
except Exception:  # pragma: no cover - dependency is present in this project
    ImapToolsError = Exception
    MailboxLoginError = Exception


class _FakeFolder:
    def __init__(self, name, readonly=False):
        self.name = name
        self.readonly = readonly


class _FakeMessage:
    def __init__(self, uid, sender="a@b.com", recipient="c@d.com", subject="Hi",
                 date_str="Mon, 01 Jan 2024 00:00:00 +0000", flags=None,
                 message_id=None):
        self.uid = uid
        self.from_ = sender
        self.to = recipient
        self.subject = subject
        self.date_str = date_str
        self.flags = flags or []
        self.headers = {}
        if message_id:
            self.headers["Message-ID"] = message_id


def _make_mailbox_mock(folders=None, messages=None):
    mb = MagicMock()
    mb.folder.list.return_value = folders or [
        _FakeFolder("INBOX"),
        _FakeFolder("Archive", readonly=True),
    ]
    mb.folder.set.return_value = None
    mb.fetch.return_value = messages if messages is not None else [
        _FakeMessage("1"), _FakeMessage("2"),
    ]
    mb.login.return_value = mb
    mb.logout.return_value = None
    return mb


def _assert_code(exc_info, expected_code):
    assert exc_info.value.code == expected_code


def test_connect_success():
    with patch("app.services.email.imap_service.MailBox", return_value=_make_mailbox_mock()) as mb_cls:
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        svc.connect()
        assert svc.is_connected() is True
        mb_cls.assert_called_once_with(
            host="imap.gmail.com", port=993, timeout=30
        )
        mb_cls.return_value.login.assert_called_once_with(
            "user@gmail.com", "app-secret", initial_folder="INBOX"
        )


def test_connect_dns_failure():
    with patch("app.services.email.imap_service.MailBox") as mb_cls:
        mb_cls.side_effect = socket.gaierror("Name does not resolve")
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="does.not.exist",
            imap_port=993,
        )
        with pytest.raises(DNSResolutionError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "dns_resolution_failed")
        assert svc.is_connected() is False


def test_connect_tls_failure():
    with patch("app.services.email.imap_service.MailBox") as mb_cls:
        mb_cls.side_effect = ssl.SSLError("certificate verify failed")
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        with pytest.raises(TLSConnectionError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "tls_failed")


def test_connect_timeout():
    with patch("app.services.email.imap_service.MailBox") as mb_cls:
        mb_cls.side_effect = socket.timeout("timed out")
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        with pytest.raises(ConnectionTimeoutError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "connection_timeout")


def test_connect_auth_failure():
    with patch("app.services.email.imap_service.MailBox") as mb_cls:
        mb = _make_mailbox_mock()
        mb.login.side_effect = MailboxLoginError(("NO",), ("OK",))
        mb_cls.return_value = mb
        svc = IMAPService(
            email_address="user@gmail.com",
            password="wrong",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        with pytest.raises(EmailAuthenticationError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "authentication_failed")
        assert svc.is_connected() is False


def test_connect_imap_error():
    with patch("app.services.email.imap_service.MailBox") as mb_cls:
        mb = _make_mailbox_mock()
        mb.login.side_effect = ImapToolsError("server error")
        mb_cls.return_value = mb
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        with pytest.raises(IMAPConnectionError) as exc_info:
            svc.connect()
        _assert_code(exc_info, "imap_connection_failed")


def test_disconnect_when_not_connected():
    svc = IMAPService(
        email_address="user@gmail.com",
        password="app-secret",
        imap_host="imap.gmail.com",
        imap_port=993,
    )
    svc.disconnect()
    assert svc.is_connected() is False


def test_list_folders():
    with patch("app.services.email.imap_service.MailBox", return_value=_make_mailbox_mock()):
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        svc.connect()
        folders = svc.list_folders()
        assert len(folders) == 2
        assert folders[0].name == "INBOX"
        assert folders[0].readonly is False
        assert folders[1].name == "Archive"
        assert folders[1].readonly is True


def test_list_folders_not_connected():
    svc = IMAPService(
        email_address="user@gmail.com",
        password="app-secret",
        imap_host="imap.gmail.com",
        imap_port=993,
    )
    with pytest.raises(IMAPConnectionError) as exc_info:
        svc.list_folders()
    _assert_code(exc_info, "not_connected")


def test_select_folder():
    with patch("app.services.email.imap_service.MailBox", return_value=_make_mailbox_mock()):
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        svc.connect()
        svc.select_folder("Archive")
        assert svc._selected_folder == "Archive"
        svc._mailbox.folder.set.assert_called_with("Archive")


def test_fetch_recent():
    with patch("app.services.email.imap_service.MailBox", return_value=_make_mailbox_mock()):
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        svc.connect()
        messages = svc.fetch_recent(limit=5)
        assert len(messages) == 2
        assert messages[0].uid == "1"
        assert messages[0].sender == "a@b.com"
        assert messages[0].subject == "Hi"
        assert messages[0].read is False


def test_fetch_recent_not_connected():
    svc = IMAPService(
        email_address="user@gmail.com",
        password="app-secret",
        imap_host="imap.gmail.com",
        imap_port=993,
    )
    with pytest.raises(IMAPConnectionError) as exc_info:
        svc.fetch_recent()
    _assert_code(exc_info, "not_connected")


def test_get_message_metadata():
    with patch("app.services.email.imap_service.MailBox", return_value=_make_mailbox_mock(
        messages=[_FakeMessage("42", message_id="<42@example.com>")]
    )):
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        svc.connect()
        meta = svc.get_message_metadata("42")
        assert meta.uid == "42"
        assert meta.message_id == "<42@example.com>"


def test_get_message_metadata_not_found():
    with patch("app.services.email.imap_service.MailBox", return_value=_make_mailbox_mock(messages=[])):
        svc = IMAPService(
            email_address="user@gmail.com",
            password="app-secret",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        svc.connect()
        with pytest.raises(MessageNotFoundError) as exc_info:
            svc.get_message_metadata("999")
        _assert_code(exc_info, "message_not_found")


def test_password_not_leaked_in_exception():
    with patch("app.services.email.imap_service.MailBox") as mb_cls:
        mb_cls.side_effect = MailboxLoginError(("NO",), ("OK",))
        svc = IMAPService(
            email_address="user@gmail.com",
            password="super-secret-app-password",
            imap_host="imap.gmail.com",
            imap_port=993,
        )
        with pytest.raises(EmailAuthenticationError) as exc_info:
            svc.connect()
        payload = exc_info.value.to_dict()
        assert "super-secret-app-password" not in str(payload)
        assert "password" not in (payload.get("details") or {})
