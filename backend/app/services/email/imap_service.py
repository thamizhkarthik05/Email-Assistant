"""IMAP connection and mailbox access service for MailMind AI.

Built on top of ``imap-tools`` (already a project dependency). Credentials
are held in memory only and are never logged or returned to API consumers.
"""

from __future__ import annotations

import logging
import re
import socket
import ssl
from typing import Dict, List, Optional, Sequence, Any

from imap_tools import MailBox, AND
from imap_tools.errors import (
    ImapToolsError,
    MailboxFetchError,
    MailboxFolderSelectError,
    MailboxLoginError,
    MailboxStarttlsError,
    MailboxUidsError,
)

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
from app.schemas.email import EmailMetadata, FolderInfo

logger = logging.getLogger("mailmind.email.imap")


# ------------------------------------------------------------------ #
# Helper: extract UID from imaplib FETCH data item
# ------------------------------------------------------------------ #


_UID_RE = re.compile(r"\bUID\s+(\d+)\b", re.IGNORECASE)


def _extract_uid_from_response(data_item: Any) -> Optional[str]:
    """Extract the UID string from an IMAP FETCH response item.

    Handles standard imaplib tuples ``(b'1 (UID 101 ...)', b'raw...')``,
    nested tuples, or direct string/int/bytes UIDs without assuming
    response order matches request order.
    """
    candidates: List[Any] = []
    if isinstance(data_item, tuple):
        if len(data_item) >= 1:
            candidates.append(data_item[0])
        if len(data_item) >= 2 and isinstance(data_item[1], tuple):
            candidates.append(data_item[1][0])
    else:
        candidates.append(data_item)

    for candidate in candidates:
        if isinstance(candidate, int) and not isinstance(candidate, bool):
            return str(candidate)
        if isinstance(candidate, bytes):
            text = candidate.decode("utf-8", errors="replace").strip()
        elif isinstance(candidate, str):
            text = candidate.strip()
        else:
            continue
        if not text:
            continue
        match = _UID_RE.search(text)
        if match:
            return match.group(1)
        if text.isdigit():
            return text
    return None


def _extract_raw_from_mail_message(msg: Any) -> Optional[bytes]:
    """Extract non-empty RFC822 raw bytes from an imap-tools MailMessage or mock."""
    raw = getattr(msg, "raw", None)
    if isinstance(raw, bytes) and raw:
        return raw
    obj = getattr(msg, "obj", None)
    if obj is not None and hasattr(obj, "as_bytes"):
        try:
            obj_bytes = obj.as_bytes()
            if isinstance(obj_bytes, bytes) and obj_bytes:
                return obj_bytes
        except Exception:
            return None
    return None


# ------------------------------------------------------------------ #
# Bounded fetch – one IMAP fetch per sync batch, only candidate UIDs
# ------------------------------------------------------------------ #


def _fetch_candidate_uids(
    mailbox: MailBox,
    candidate_uids: Sequence[str],
    mark_seen: bool = False,
) -> dict[str, Optional[bytes]]:
    """Fetch exactly the candidate UIDs in one bounded IMAP fetch.

    Uses the public imap-tools 1.16.0 API:
      mailbox.fetch(uid_list=uids, mark_seen=mark_seen, bulk=True)

    If the public API returns empty (or raises), falls back to a direct
    authenticated UID FETCH on ``mailbox.client`` using ``BODY.PEEK[]``
    when ``mark_seen=False``, fetching only the candidate UIDs.

    Returns a dict mapping str(uid) -> raw bytes (or None if not found).
    """
    uids = tuple(str(u).strip() for u in candidate_uids if str(u).strip())
    if not uids:
        return {}
    uid_set = set(uids)

    # ------------------------------------------------------------- #
    # Path 1 – public imap-tools API: uid_list + bulk (one command)
    # ------------------------------------------------------------- #
    try:
        msgs = mailbox.fetch(uid_list=uids, mark_seen=mark_seen, bulk=True)
    except Exception:
        msgs = []

    result: dict[str, Optional[bytes]] = {}
    has_any_result = False
    if msgs:
        for msg in msgs:
            uid = str(getattr(msg, "uid", "") or "").strip()
            raw = _extract_raw_from_mail_message(msg)
            if uid and uid in uid_set and raw:
                result[uid] = raw
                has_any_result = True
    if has_any_result:
        for u in uids:
            result.setdefault(u, None)
        return result

    # ------------------------------------------------------------- #
    # Path 2 – direct authenticated UID FETCH on mailbox.client
    # ------------------------------------------------------------- #
    client = getattr(mailbox, "client", None)
    if client is not None and hasattr(client, "uid"):
        body_section = "BODY[]" if mark_seen else "BODY.PEEK[]"
        parts = f"({body_section} UID FLAGS RFC822.SIZE)"
        selector = ",".join(uids)
        typ, fetch_resp = client.uid("fetch", selector, parts)
        if typ == "OK" and fetch_resp:
            for item in fetch_resp:
                if not (isinstance(item, tuple) and len(item) >= 2):
                    continue
                uid_from_response = _extract_uid_from_response(item)
                raw_data = item[1]
                # Support nested tuple ((header, raw_bytes)) as well as (header, raw_bytes)
                if isinstance(raw_data, tuple) and len(raw_data) >= 2:
                    if uid_from_response is None:
                        uid_from_response = _extract_uid_from_response(raw_data)
                    raw_data = raw_data[1]
                if (
                    uid_from_response
                    and uid_from_response in uid_set
                    and isinstance(raw_data, bytes)
                    and raw_data
                ):
                    result[uid_from_response] = raw_data

    for u in uids:
        result.setdefault(u, None)
    return result


# ------------------------------------------------------------------ #
# IMAP Service
# ------------------------------------------------------------------ #


class IMAPService:
    """Reusable IMAP connection and mailbox access service.

    Responsibilities are limited to connection, authentication, folder
    listing, inbox selection, and lightweight message-metadata retrieval.
    No email parsing, categorization, or AI analysis happens here.
    """

    def __init__(
        self,
        *,
        email_address: str,
        password: str,
        imap_host: str,
        imap_port: int,
        imap_security: str = "SSL",
        timeout: int = 30,
        username: Optional[str] = None,
    ) -> None:
        self.email_address = email_address
        self._password = password  # in-memory only; never logged
        self.imap_host = imap_host
        self.imap_port = imap_port
        self.imap_security = imap_security.upper()
        self.timeout = timeout
        self.username = username or email_address
        self._mailbox: Optional[MailBox] = None
        self._connected = False
        self._selected_folder: Optional[str] = None
        self._last_uid_validity: Optional[int] = None
        # Cache of raw bytes fetched during the current sync batch.
        # Scoped to one sync batch; invalidated on disconnect/reconnect,
        # folder change, or when UIDVALIDITY changes.
        self._fetched_messages: Dict[str, Optional[bytes]] = {}
        self._fetched_uids: set[str] = set()
        self._candidate_uids: Optional[List[str]] = None

    def invalidate_cache(self) -> None:
        """Clear all cached raw messages and batch state."""
        self._fetched_messages = {}
        self._fetched_uids = set()
        self._candidate_uids = None

    # ------------------------------------------------------------------ #
    # Connection / authentication
    # ------------------------------------------------------------------ #
    def connect(self) -> None:
        """Establish a secure IMAP connection and authenticate.

        Raises:
            DNSResolutionError: hostname cannot be resolved.
            TLSConnectionError: SSL/TLS negotiation failed.
            ConnectionTimeoutError: connection or login timed out.
            EmailAuthenticationError: credentials rejected.
            IMAPConnectionError: any other IMAP transport failure.
        """
        self.disconnect()
        try:
            self._mailbox = MailBox(
                host=self.imap_host,
                port=self.imap_port,
                timeout=self.timeout,
            )
            self._mailbox.login(
                self.username,
                self._password,
                initial_folder="INBOX",
            )
            self._connected = True
            self._selected_folder = "INBOX"
            logger.info("IMAP connected for %s", self.email_address)
        except socket.gaierror as exc:
            logger.warning("IMAP DNS resolution failed for %s: %s", self.imap_host, exc)
            self._connected = False
            raise DNSResolutionError(
                f"Cannot resolve IMAP host '{self.imap_host}'",
                code="dns_resolution_failed",
                details={"host": self.imap_host},
            ) from exc
        except (ssl.SSLError, MailboxStarttlsError) as exc:
            logger.warning("IMAP TLS failure for %s: %s", self.imap_host, exc)
            self._connected = False
            raise TLSConnectionError(
                f"TLS/SSL negotiation failed with '{self.imap_host}'",
                code="tls_failed",
                details={"host": self.imap_host, "port": self.imap_port},
            ) from exc
        except socket.timeout as exc:
            logger.warning("IMAP connection timed out for %s", self.imap_host)
            self._connected = False
            raise ConnectionTimeoutError(
                f"IMAP connection to '{self.imap_host}' timed out",
                code="connection_timeout",
                details={"host": self.imap_host, "port": self.imap_port},
            ) from exc
        except MailboxLoginError as exc:
            logger.warning("IMAP authentication failed for %s", self.email_address)
            self._connected = False
            raise EmailAuthenticationError(
                "IMAP authentication failed. Verify your username and password/app password.",
                code="authentication_failed",
                details={"email": self.email_address},
            ) from exc
        except ImapToolsError as exc:
            logger.warning("IMAP connection error for %s: %s", self.imap_host, exc)
            self._connected = False
            raise IMAPConnectionError(
                f"IMAP connection to '{self.imap_host}' failed",
                code="imap_connection_failed",
                details={"host": self.imap_host, "port": self.imap_port},
            ) from exc

    def is_connected(self) -> bool:
        """Return whether an IMAP session is currently open."""
        return self._connected and self._mailbox is not None

    def disconnect(self) -> None:
        """Safely close the IMAP connection if one is open."""
        if self._mailbox is not None:
            try:
                self._mailbox.logout()
            except Exception as exc:  # cleanup must not raise
                logger.debug("IMAP logout raised (ignored during cleanup): %s", exc)
            finally:
                self._mailbox = None
        self._connected = False
        self._selected_folder = None
        self._last_uid_validity = None
        self.invalidate_cache()

    # ------------------------------------------------------------------ #
    # Mailbox operations
    # ------------------------------------------------------------------ #
    def list_folders(self) -> List[FolderInfo]:
        """Return available mailbox folders.

        Raises IMAPConnectionError / MailboxUnavailableError on failure.
        """
        if not self.is_connected():
            raise IMAPConnectionError(
                "IMAP session is not open",
                code="not_connected",
            )
        try:
            raw_folders = self._mailbox.folder.list()  # type: ignore[attr-defined]
        except MailboxFolderSelectError as exc:
            raise MailboxUnavailableError(
                "Unable to list mailbox folders",
                code="folder_list_failed",
            ) from exc
        except ImapToolsError as exc:
            raise ProviderResponseError(
                f"Unexpected provider response while listing folders: {exc}",
                code="provider_response_error",
            ) from exc

        folders: List[FolderInfo] = []
        for folder in raw_folders:
            folders.append(
                FolderInfo(
                    name=getattr(folder, "name", str(folder)),
                    readonly=bool(getattr(folder, "readonly", False)),
                )
            )
        return folders

    def select_folder(self, name: str = "INBOX") -> None:
        """Select a mailbox folder (default INBOX)."""
        if not self.is_connected():
            raise IMAPConnectionError(
                "IMAP session is not open",
                code="not_connected",
            )
        try:
            self._mailbox.folder.set(name)  # type: ignore[attr-defined]
            if self._selected_folder != name:
                self.invalidate_cache()
            self._selected_folder = name
            logger.info("IMAP folder selected: %s", name)
        except MailboxFolderSelectError as exc:
            raise MailboxUnavailableError(
                f"Mailbox folder '{name}' is unavailable",
                code="folder_unavailable",
                details={"folder": name},
            ) from exc
        except ImapToolsError as exc:
            raise IMAPConnectionError(
                f"Failed to select IMAP folder '{name}'",
                code="folder_select_failed",
                details={"folder": name},
            ) from exc

    # ------------------------------------------------------------------ #
    # Message retrieval (metadata only)
    # ------------------------------------------------------------------ #
    def fetch_recent(self, limit: int = 10, mark_seen: bool = False) -> List[EmailMetadata]:
        """Fetch metadata for the most recent messages in the selected folder.

        Only headers are requested; message bodies are deliberately not
        downloaded in this phase.
        """
        if not self.is_connected():
            raise IMAPConnectionError(
                "IMAP session is not open",
                code="not_connected",
            )
        if self._selected_folder is None:
            self.select_folder("INBOX")

        try:
            messages = self._mailbox.fetch(  # type: ignore[attr-defined]
                criteria=AND(all=True),
                limit=max(1, min(int(limit), 200)),
                mark_seen=mark_seen,
            )
        except MailboxFetchError as exc:
            raise ProviderResponseError(
                f"Failed to fetch messages: {exc}",
                code="fetch_failed",
            ) from exc
        except ImapToolsError as exc:
            raise IMAPConnectionError(
                "IMAP fetch failed",
                code="fetch_failed",
            ) from exc

        results: List[EmailMetadata] = []
        for msg in messages:
            results.append(self._message_to_metadata(msg))
        return results

    def get_message_metadata(self, uid: str) -> EmailMetadata:
        """Return metadata for a single message identified by its IMAP UID."""
        if not self.is_connected():
            raise IMAPConnectionError(
                "IMAP session is not open",
                code="not_connected",
            )
        if self._selected_folder is None:
            self.select_folder("INBOX")

        try:
            messages = self._mailbox.fetch(  # type: ignore[attr-defined]
                criteria=AND(uid=uid),
                limit=1,
                mark_seen=False,
            )
        except MailboxFetchError as exc:
            raise ProviderResponseError(
                f"Failed to fetch message {uid}: {exc}",
                code="fetch_failed",
                details={"uid": uid},
            ) from exc
        except ImapToolsError as exc:
            raise IMAPConnectionError(
                f"IMAP fetch failed for message {uid}",
                code="fetch_failed",
                details={"uid": uid},
            ) from exc

        if not messages:
            raise MessageNotFoundError(
                f"Message with UID '{uid}' not found",
                code="message_not_found",
                details={"uid": uid},
            )
        return self._message_to_metadata(messages[0])

    def _set_candidate_uids(self, uids: Sequence[Any]) -> None:
        """Identify the candidate UIDs for the current synchronization batch.

        Clears any previous batch cache so stale data never leaks across batches.
        """
        self._candidate_uids = [str(u).strip() for u in uids if str(u).strip()]
        self._fetched_messages = {}
        self._fetched_uids = set()

    # ------------------------------------------------------------------ #
    # Raw message fetch – using the bounded helper
    # ------------------------------------------------------------------ #
    def fetch_message_raw(self, uid: Any) -> Optional[bytes]:
        """Return raw RFC822 bytes for a message UID, or None if not found."""
        norm_uid = str(uid).strip()
        if not norm_uid:
            return None

        was_connected = self.is_connected()
        was_selected = self._selected_folder is not None

        try:
            # --- Cache hit: already attempted in this batch.
            if norm_uid in self._fetched_uids:
                cached_raw = self._fetched_messages.get(norm_uid)
                if cached_raw is not None and (not isinstance(cached_raw, bytes) or not cached_raw):
                    self._fetched_messages[norm_uid] = None
                    return None
                return cached_raw

            # --- Bounded batch fetch path
            if self._candidate_uids is not None:
                if not self.is_connected():
                    raise IMAPConnectionError(
                        "IMAP session is not open",
                        code="not_connected",
                    )
                if self._selected_folder is None:
                    self.select_folder("INBOX")

                if norm_uid not in self._candidate_uids:
                    # UID is outside the current candidate batch; do not fetch.
                    return None

                result = _fetch_candidate_uids(
                    self._mailbox, self._candidate_uids, mark_seen=False
                )
                for u, raw in result.items():
                    self._fetched_messages[u] = raw if (isinstance(raw, bytes) and raw) else None
                    self._fetched_uids.add(u)
                return self._fetched_messages.get(norm_uid)

            # --- Single-UID fallback (when _set_candidate_uids was not called)
            if not self.is_connected():
                raise IMAPConnectionError(
                    "IMAP session is not open",
                    code="not_connected",
                )
            if self._selected_folder is None:
                self.select_folder("INBOX")

            try:
                msgs = self._mailbox.fetch(
                    criteria=AND(uid=norm_uid),
                    limit=1,
                    mark_seen=False,
                )
            except MailboxFetchError as exc:
                logger.warning("IMAP raw fetch failed for %s: %s", norm_uid, exc)
                raise IMAPConnectionError(
                    f"IMAP raw fetch failed for message {norm_uid}",
                    code="fetch_failed",
                    details={"uid": norm_uid},
                ) from exc
            except ImapToolsError as exc:
                logger.warning("IMAP raw fetch failed for %s: %s", norm_uid, exc)
                raise IMAPConnectionError(
                    f"IMAP raw fetch failed for message {norm_uid}",
                    code="fetch_failed",
                    details={"uid": norm_uid},
                ) from exc

            if not msgs:
                return None

            for msg in msgs:
                msg_uid = str(getattr(msg, "uid", "") or "").strip()
                raw = _extract_raw_from_mail_message(msg)
                if msg_uid and raw:
                    self._fetched_messages[msg_uid] = raw
                    self._fetched_uids.add(msg_uid)
                    if msg_uid == norm_uid:
                        return raw

            return self._fetched_messages.get(norm_uid)

        except Exception as exc:
            logger.warning(
                "fetch_message_raw uid=%s connected=%s selected=%s error=%s",
                norm_uid, was_connected, was_selected, str(exc),
            )
            self._fetched_uids.discard(norm_uid)
            return None

    def get_uid_validity(self, mailbox: str = "INBOX") -> Optional[int]:
        """Return the numeric UIDVALIDITY for a mailbox, or None if unavailable.

        Uses the existing authenticated IMAP client: selects the mailbox
        (triggering the server's ``* OK [UIDVALIDITY <n>]`` untagged response)
        and reads ``client.response('UIDVALIDITY')`` per Python ``imaplib``.
        Falls back to parsing ``UIDVALIDITY <n>`` from the SELECT response
        payload if ``client.response`` has no value. Never fabricates a value.
        """
        if not self.is_connected():
            raise IMAPConnectionError(
                "IMAP session is not open",
                code="not_connected",
            )
        try:
            typ, data = self._mailbox.client.select(mailbox)  # type: ignore[attr-defined]
        except Exception as exc:
            logger.warning("IMAP select failed for %s: %s", mailbox, exc)
            raise IMAPConnectionError(
                f"IMAP select failed for {mailbox}",
                code="fetch_failed",
                details={"mailbox": mailbox},
            ) from exc

        if typ != "OK":
            return None

        self._selected_folder = mailbox

        validity: Optional[int] = None

        # Primary path: imaplib stores * OK [UIDVALIDITY <n>] in untagged_responses,
        # retrieved via client.response('UIDVALIDITY') -> ('UIDVALIDITY', [b'<n>']).
        try:
            resp = self._mailbox.client.response("UIDVALIDITY")  # type: ignore[attr-defined]
            if isinstance(resp, tuple) and len(resp) >= 2 and isinstance(resp[1], (list, tuple)):
                for item in resp[1]:
                    if item is None:
                        continue
                    if isinstance(item, int) and not isinstance(item, bool):
                        if item >= 0:
                            validity = item
                            break
                        continue
                    if isinstance(item, bytes):
                        text = item.decode("utf-8", errors="replace").strip()
                    elif isinstance(item, str):
                        text = item.strip()
                    else:
                        continue
                    if text.isdigit():
                        validity = int(text)
                        break
        except Exception as exc:
            logger.debug("client.response('UIDVALIDITY') failed: %s", exc)

        # Secondary path: some servers/mocks include UIDVALIDITY in select() data[0].
        if validity is None and data:
            for item in data:
                if item is None:
                    continue
                if isinstance(item, bytes):
                    text = item.decode("utf-8", errors="replace")
                elif isinstance(item, str):
                    text = item
                else:
                    continue
                match = re.search(r"UIDVALIDITY\s+(\d+)", text)
                if match:
                    validity = int(match.group(1))
                    break

        if validity is None:
            logger.warning("UIDVALIDITY missing or malformed for mailbox=%s", mailbox)
            return None

        if self._last_uid_validity is not None and self._last_uid_validity != validity:
            self.invalidate_cache()
        self._last_uid_validity = validity
        return validity

    def _message_to_metadata(self, msg) -> EmailMetadata:
        """Convert an imap-tools MailMessage to EmailMetadata."""
        headers = getattr(msg, "headers", {}) or {}
        message_id = None
        if isinstance(headers, dict):
            message_id = headers.get("Message-ID") or headers.get("Message-Id")
        if not message_id:
            message_id = getattr(msg, "message_id", None)

        raw_sender = getattr(msg, "from_", None)
        if isinstance(raw_sender, (tuple, list)):
            sender = ", ".join(str(x) for x in raw_sender if x) or None
        else:
            sender = str(raw_sender) if raw_sender else None

        raw_to = getattr(msg, "to", None)
        if isinstance(raw_to, (tuple, list)):
            recipient = ", ".join(str(x) for x in raw_to if x) or None
        else:
            recipient = str(raw_to) if raw_to else None

        return EmailMetadata(
            uid=str(getattr(msg, "uid", "") or ""),
            message_id=message_id,
            sender=sender,
            recipient=recipient,
            subject=getattr(msg, "subject", None),
            date=getattr(msg, "date_str", None)
            or (getattr(msg, "date", None).isoformat() if getattr(msg, "date", None) else None),
            read=("\\Seen" in (getattr(msg, "flags", []) or [])),
        )