"""Comprehensive regression tests for bounded IMAP fetch, cache lifecycle, and sync batching."""

from email import message_from_bytes
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.database.repositories import AttachmentRepository, EmailRepository, SyncRepository
from app.database.session import reset_engine_for_tests, session_scope, stable_account_id
from app.schemas.email_account import EmailAccountConfigureRequest
from app.services.email.email_account_service import email_account_service
from app.services.email.imap_service import (
    IMAPService,
    _extract_uid_from_response,
    _fetch_candidate_uids,
)
from app.services.email_processing.deduplication_service import DeduplicationService
from app.services.email_processing.sync_service import SyncService

RAW_WITH_ATTACHMENT_AND_REFS = (
    b"From: Alice <alice@example.com>\r\n"
    b"To: Bob <bob@example.com>\r\n"
    b"Subject: Project Update\r\n"
    b"Date: Mon, 01 Jan 2024 10:00:00 +0000\r\n"
    b"Message-ID: <msg-attach-1@example.com>\r\n"
    b"References: <root-0@example.com> <prev-1@example.com>\r\n"
    b"MIME-Version: 1.0\r\n"
    b"Content-Type: multipart/mixed; boundary=\"BOUND123\"\r\n"
    b"\r\n"
    b"--BOUND123\r\n"
    b"Content-Type: text/plain; charset=\"utf-8\"\r\n"
    b"\r\n"
    b"See attached report.\r\n"
    b"--BOUND123\r\n"
    b"Content-Type: text/plain; name=\"report.txt\"\r\n"
    b"Content-Disposition: attachment; filename=\"report.txt\"\r\n"
    b"\r\n"
    b"hello attachment\r\n"
    b"--BOUND123--\r\n"
)


def _make_real_mail_message(uid: str, raw_bytes: bytes) -> SimpleNamespace:
    """Simulate real imap_tools.MailMessage (has .uid and .obj, NO .raw)."""
    return SimpleNamespace(uid=uid, obj=message_from_bytes(raw_bytes))


def _make_connected_imap_service(mailbox_mock: MagicMock) -> IMAPService:
    svc = IMAPService(
        email_address="user@example.com",
        password="secret",
        imap_host="imap.example.com",
        imap_port=993,
    )
    svc._mailbox = mailbox_mock
    svc._connected = True
    svc._selected_folder = "INBOX"
    return svc


def test_public_api_extracts_obj_as_bytes_and_preserves_mark_seen_false() -> None:
    """Real MailMessage objects use .obj (no .raw) and pass mark_seen=False, bulk=True."""
    mb = MagicMock()
    mb.fetch.return_value = iter([
        _make_real_mail_message("101", b"Subject: One\r\n\r\nBody1"),
        _make_real_mail_message("102", b"Subject: Two\r\n\r\nBody2"),
    ])

    result = _fetch_candidate_uids(mb, ["101", "102"], mark_seen=False)

    mb.fetch.assert_called_once_with(uid_list=("101", "102"), mark_seen=False, bulk=True)
    assert b"Body1" in result["101"]
    assert b"Body2" in result["102"]
    mb.client.uid.assert_not_called()


def test_public_api_empty_iterator_triggers_client_uid_peek_fallback() -> None:
    """Empty public fetch falls back to mailbox.client.uid('fetch', ..., BODY.PEEK[]) without BODY[]."""
    mb = MagicMock()
    mb.fetch.return_value = iter([])
    mb.client.uid.return_value = (
        "OK",
        [
            (b"2 (UID 202 FLAGS (\\Seen) BODY[] {22}", b"Subject: B\r\n\r\nBody2"),
            b")",
            (b"1 (UID 101 FLAGS () BODY[] {22}", b"Subject: A\r\n\r\nBody1"),
            b")",
        ],
    )

    result = _fetch_candidate_uids(mb, ["101", "202", "303"], mark_seen=False)

    mb.client.uid.assert_called_once()
    cmd, selector, parts = mb.client.uid.call_args[0]
    assert cmd == "fetch"
    assert selector == "101,202,303"
    assert "BODY.PEEK[]" in parts
    assert "BODY[]" not in parts
    # Out-of-order responses mapped by actual UID, missing UID 303 -> None
    assert result["101"] == b"Subject: A\r\n\r\nBody1"
    assert result["202"] == b"Subject: B\r\n\r\nBody2"
    assert result["303"] is None


def test_public_api_exception_triggers_safe_fallback() -> None:
    """Public API exception falls back to mailbox.client.uid safely."""
    mb = MagicMock()
    mb.fetch.side_effect = RuntimeError("imap-tools parse error")
    mb.client.uid.return_value = (
        "OK",
        [(b"1 (UID 55 BODY[] {18}", b"Subject: X\r\n\r\nHi")],
    )

    result = _fetch_candidate_uids(mb, ["55"], mark_seen=False)
    assert result == {"55": b"Subject: X\r\n\r\nHi"}


def test_extract_uid_from_response_handles_formats() -> None:
    """Verify int, str, bytes, and imaplib header formats."""
    assert _extract_uid_from_response((b"1 (UID 42 FLAGS () BODY[] {10}", b"raw")) == "42"
    assert _extract_uid_from_response(("2 (UID 99 BODY[] {5}", b"raw")) == "99"
    assert _extract_uid_from_response((123, b"raw")) == "123"
    assert _extract_uid_from_response(("456", b"raw")) == "456"
    assert _extract_uid_from_response(b")") is None


def test_cache_reuse_reset_disconnect_reconnect_and_uidvalidity() -> None:
    """Verify full cache lifecycle: reuse, batch reset, disconnect, reconnect, UIDVALIDITY."""
    mb = MagicMock()
    mb.fetch.return_value = iter([
        _make_real_mail_message("1", b"Subject: 1\r\n\r\nOne"),
        _make_real_mail_message("2", b"Subject: 2\r\n\r\nTwo"),
    ])
    svc = _make_connected_imap_service(mb)

    # Batch 1: first UID triggers 1 bounded fetch; second & missing UID reuse cache
    svc._set_candidate_uids(["1", "2", "3"])
    assert b"One" in svc.fetch_message_raw(1)  # integer UID normalized
    assert b"Two" in svc.fetch_message_raw("2")
    assert svc.fetch_message_raw("3") is None  # missing UID cached as None
    assert mb.fetch.call_count == 1

    # New batch resets cache and triggers fresh fetch
    mb.fetch.return_value = iter([
        _make_real_mail_message("4", b"Subject: 4\r\n\r\nFour"),
    ])
    svc._set_candidate_uids(["4"])
    assert svc.fetch_message_raw("1") is None  # outside current batch
    assert b"Four" in svc.fetch_message_raw("4")
    assert mb.fetch.call_count == 2

    # UIDVALIDITY change invalidates cache
    mb.client.select.side_effect = [
        ("OK", [b"123"]),
        ("OK", [b"123"]),
    ]
    mb.client.response.side_effect = [
        ("UIDVALIDITY", [b"100"]),
        ("UIDVALIDITY", [b"200"]),
    ]
    assert svc.get_uid_validity("INBOX") == 100
    assert svc._fetched_messages  # still populated
    assert svc.get_uid_validity("INBOX") == 200
    assert svc._fetched_messages == {}
    assert svc._candidate_uids is None

    # Disconnect clears cache
    svc._set_candidate_uids(["5"])
    svc._fetched_messages["5"] = b"cached"
    svc.disconnect()
    assert svc._fetched_messages == {}
    assert svc._fetched_uids == set()
    assert svc._candidate_uids is None


def test_failed_fetch_does_not_poison_cache() -> None:
    """If _fetch_candidate_uids raises, the UID is not cached as permanently missing."""
    mb = MagicMock()
    svc = _make_connected_imap_service(mb)
    svc._set_candidate_uids(["10"])

    with patch("app.services.email.imap_service._fetch_candidate_uids", side_effect=OSError("network blip")):
        assert svc.fetch_message_raw("10") is None
    assert "10" not in svc._fetched_uids


def test_sync_batch_boundaries_and_attachment_persistence(monkeypatch) -> None:
    """SyncService sets candidate UIDs per batch (<= batch_size) and persists attachments & references."""
    reset_engine_for_tests()
    email_account_service.disconnect()
    email_account_service.configure(
        EmailAccountConfigureRequest(
            provider="custom",
            email_address="user@example.com",
            imap_host="imap.example.com",
            imap_port=993,
            imap_security="SSL",
            smtp_host="smtp.example.com",
            smtp_port=465,
            smtp_security="SSL",
            password="secret",
        )
    )

    uids = ["10", "20", "30"]
    mb = MagicMock()
    mb.client.select.return_value = ("OK", [b"3 (UIDVALIDITY 777)"])

    def fake_fetch(*args, **kwargs):
        uid_list = kwargs.get("uid_list")
        if uid_list is not None:
            return iter([
                _make_real_mail_message(str(u), RAW_WITH_ATTACHMENT_AND_REFS)
                for u in uid_list
            ])
        # list_recent_uids via fetch_recent
        return [
            SimpleNamespace(uid=u, headers={}, message_id=f"<m{u}@ex>", from_="a@b", to="c@d", subject="S", date_str=None, flags=[])
            for u in uids
        ]

    mb.fetch.side_effect = fake_fetch

    recorded_batches: list[list[str]] = []
    orig_set = IMAPService._set_candidate_uids

    def spy_set_candidate_uids(self, batch_uids):
        recorded_batches.append(list(batch_uids))
        return orig_set(self, batch_uids)

    monkeypatch.setattr("app.services.email.imap_service.MailBox", lambda **kw: mb)
    monkeypatch.setattr(IMAPService, "_set_candidate_uids", spy_set_candidate_uids)

    svc = SyncService(
        email_repository=EmailRepository(),
        attachment_repository=AttachmentRepository(),
        sync_repository=SyncRepository(),
        deduplication_service=DeduplicationService(EmailRepository()),
    )
    acct = stable_account_id("user@example.com")
    result = svc.sync(account_id=acct, mailbox="INBOX", batch_size=2)

    assert result.sync_status == "completed"
    assert result.messages_found == 3
    assert result.messages_new == 3
    # Strictly bounded per batch: [10, 20], then [30]
    assert recorded_batches == [["10", "20"], ["30"]]

    with session_scope() as session:
        repo = EmailRepository()
        emails = repo.list_emails(session, acct, "INBOX")
        assert len(emails) == 3
        attachments = repo.get_attachments(session, emails[0].id)
        assert len(attachments) == 1
        assert attachments[0].filename == "report.txt"
        # Ensure References list was joined cleanly (not character-by-character JSON)
        assert emails[0].references == "root-0@example.com, prev-1@example.com"


def test_reconnect_clears_cache(monkeypatch) -> None:
    """Calling connect() clears any stale per-batch cache."""
    mb = MagicMock()
    svc = _make_connected_imap_service(mb)
    svc._set_candidate_uids(["1"])
    svc._fetched_messages["1"] = b"stale"
    svc._fetched_uids.add("1")

    monkeypatch.setattr("app.services.email.imap_service.MailBox", lambda **kw: mb)
    svc.connect()
    assert svc._fetched_messages == {}
    assert svc._fetched_uids == set()
    assert svc._candidate_uids is None


def test_checkpoint_advances_past_duplicates_and_stops_at_gap(monkeypatch) -> None:
    """Checkpoint stops at first unprocessed UID and advances past verified duplicates on retry."""
    reset_engine_for_tests()
    email_account_service.disconnect()
    email_account_service.configure(
        EmailAccountConfigureRequest(
            provider="custom",
            email_address="user@example.com",
            imap_host="imap.example.com",
            imap_port=993,
            imap_security="SSL",
            smtp_host="smtp.example.com",
            smtp_port=465,
            smtp_security="SSL",
            password="secret",
        )
    )

    mb = MagicMock()
    mb.client.select.return_value = ("OK", [b"3 (UIDVALIDITY 555)"])
    monkeypatch.setattr("app.services.email.imap_service.MailBox", lambda **kw: mb)

    # Sync 1: UIDs 1, 2, 3 where UID 2 is missing -> checkpoint stops at "1"
    def fetch_sync1(*args, **kwargs):
        uid_list = kwargs.get("uid_list")
        if uid_list is not None:
            return iter([
                _make_real_mail_message("1", RAW_WITH_ATTACHMENT_AND_REFS),
                _make_real_mail_message("3", RAW_WITH_ATTACHMENT_AND_REFS),
            ])
        return [
            SimpleNamespace(uid=u, headers={}, message_id=f"<m{u}@ex>", from_="a@b", to="c@d", subject="S", date_str=None, flags=[])
            for u in ("1", "2", "3")
        ]

    mb.fetch.side_effect = fetch_sync1
    svc = SyncService(
        email_repository=EmailRepository(),
        attachment_repository=AttachmentRepository(),
        sync_repository=SyncRepository(),
        deduplication_service=DeduplicationService(EmailRepository()),
    )
    acct = stable_account_id("user@example.com")
    r1 = svc.sync(account_id=acct, mailbox="INBOX")
    assert r1.messages_new == 2
    with session_scope() as session:
        assert SyncRepository().get_sync_state(session, acct, "INBOX").last_processed_uid == "1"

    # Sync 2: UID 2 now succeeds; UIDs 1 & 3 are verified duplicates -> checkpoint advances to "3"
    def fetch_sync2(*args, **kwargs):
        uid_list = kwargs.get("uid_list")
        if uid_list is not None:
            return iter([_make_real_mail_message(str(u), RAW_WITH_ATTACHMENT_AND_REFS) for u in uid_list])
        return [
            SimpleNamespace(uid=u, headers={}, message_id=f"<m{u}@ex>", from_="a@b", to="c@d", subject="S", date_str=None, flags=[])
            for u in ("1", "2", "3")
        ]

    mb.fetch.side_effect = fetch_sync2
    r2 = svc.sync(account_id=acct, mailbox="INBOX")
    assert r2.messages_new == 1
    assert r2.messages_skipped == 2
    with session_scope() as session:
        assert SyncRepository().get_sync_state(session, acct, "INBOX").last_processed_uid == "3"


def test_message_to_metadata_handles_tuple_recipients() -> None:
    """imap-tools MailMessage.to is a tuple; _message_to_metadata normalizes it to str."""
    svc = IMAPService(
        email_address="user@example.com",
        password="secret",
        imap_host="imap.example.com",
        imap_port=993,
    )
    msg = SimpleNamespace(
        uid="42",
        headers={},
        message_id="<m42@example.com>",
        from_="sender@example.com",
        to=("a@example.com", "b@example.com"),
        subject="Hello",
        date_str="Mon, 01 Jan 2024 00:00:00 +0000",
        flags=[],
    )
    meta = svc._message_to_metadata(msg)
    assert meta.recipient == "a@example.com, b@example.com"
    assert meta.sender == "sender@example.com"


def test_get_uid_validity_valid_missing_malformed_and_unexpected() -> None:
    """Verify get_uid_validity parses imaplib response('UIDVALIDITY') and never fabricates values."""
    mb = MagicMock()
    svc = _make_connected_imap_service(mb)

    # Valid imaplib response('UIDVALIDITY')
    mb.client.select.return_value = ("OK", [b"42"])
    mb.client.response.return_value = ("UIDVALIDITY", [b"987654321"])
    val = svc.get_uid_validity("INBOX")
    assert val == 987654321
    assert isinstance(val, int)

    # Missing UIDVALIDITY (bare message count in select, [None] in response)
    mb.client.select.return_value = ("OK", [b"42"])
    mb.client.response.return_value = ("UIDVALIDITY", [None])
    assert svc.get_uid_validity("INBOX") is None

    # Malformed non-numeric UIDVALIDITY
    mb.client.select.return_value = ("OK", [b"42"])
    mb.client.response.return_value = ("UIDVALIDITY", [b"not-a-number"])
    assert svc.get_uid_validity("INBOX") is None

    # Unexpected response structure
    mb.client.select.return_value = ("OK", [b"42"])
    mb.client.response.return_value = "unexpected-string"
    assert svc.get_uid_validity("INBOX") is None


def test_uidvalidity_change_resets_checkpoint_when_new_mailbox_has_gap(monkeypatch) -> None:
    """When UIDVALIDITY changes, checkpoint reflects the new UIDVALIDITY space (not stale old UIDs)."""
    reset_engine_for_tests()
    email_account_service.disconnect()
    email_account_service.configure(
        EmailAccountConfigureRequest(
            provider="custom",
            email_address="user@example.com",
            imap_host="imap.example.com",
            imap_port=993,
            imap_security="SSL",
            smtp_host="smtp.example.com",
            smtp_port=465,
            smtp_security="SSL",
            password="secret",
        )
    )

    mb = MagicMock()
    monkeypatch.setattr("app.services.email.imap_service.MailBox", lambda **kw: mb)

    # Sync 1 under UIDVALIDITY=100: UID "1" succeeds -> checkpoint "1"
    mb.client.select.return_value = ("OK", [b"1"])
    mb.client.response.return_value = ("UIDVALIDITY", [b"100"])
    mb.fetch.side_effect = [
        [SimpleNamespace(uid="1", headers={}, message_id="<m1@ex>", from_="a@b", to=("c@d",), subject="S", date_str=None, flags=[])],
        iter([_make_real_mail_message("1", RAW_WITH_ATTACHMENT_AND_REFS)]),
    ]
    svc = SyncService(
        email_repository=EmailRepository(),
        attachment_repository=AttachmentRepository(),
        sync_repository=SyncRepository(),
        deduplication_service=DeduplicationService(EmailRepository()),
    )
    acct = stable_account_id("user@example.com")
    r1 = svc.sync(account_id=acct, mailbox="INBOX")
    assert r1.messages_new == 1
    with session_scope() as session:
        st1 = SyncRepository().get_sync_state(session, acct, "INBOX")
        assert st1.uid_validity == "100"
        assert st1.last_processed_uid == "1"

    # Sync 2 under new UIDVALIDITY=200: UID "1" fails fetch -> checkpoint resets to None under new validity
    mb.client.response.return_value = ("UIDVALIDITY", [b"200"])
    mb.fetch.side_effect = [
        [SimpleNamespace(uid="1", headers={}, message_id="<m1@ex>", from_="a@b", to=("c@d",), subject="S", date_str=None, flags=[])],
        iter([]),
    ]
    mb.client.uid.return_value = ("OK", [])
    r2 = svc.sync(account_id=acct, mailbox="INBOX")
    assert r2.messages_new == 0
    with session_scope() as session:
        st2 = SyncRepository().get_sync_state(session, acct, "INBOX")
        assert st2.uid_validity == "200"
        assert st2.last_processed_uid is None
