"""IMAP connection and mailbox access service for MailMind AI.

Built on top of ``imap-tools`` (already a project dependency). Credentials
are held in memory only and are never logged or returned to API consumers.
"""

import logging
import re
import socket
import ssl
from typing import List, Optional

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

    def fetch_message_raw(self, uid: str) -> Optional[bytes]:
        """Fetch raw RFC822 bytes for a single message identified by UID.

        Used by Phase 3 email processing to obtain full message content
        for MIME parsing. Returns ``None`` if the message is not found.
        """
        if not self.is_connected():
            raise IMAPConnectionError(
                "IMAP session is not open",
                code="not_connected",
            )
        if self._selected_folder is None:
            self.select_folder("INBOX")

        try:
            typ, data = self._mailbox.client.fetch(uid, "(RFC822)")  # type: ignore[attr-defined]
        except Exception as exc:  # imaplib errors
            logger.warning("IMAP raw fetch failed for %s: %s", uid, exc)
            raise IMAPConnectionError(
                f"IMAP raw fetch failed for message {uid}",
                code="fetch_failed",
                details={"uid": uid},
            ) from exc

        if typ != "OK" or not data:
            return None

        # imaplib returns a list of (uid, bytes) tuples or raw bytes.
        for item in data:
            if isinstance(item, tuple) and len(item) == 2:
                return item[1]
            if isinstance(item, bytes):
                return item
        return None

    def get_uid_validity(self, mailbox: str = "INBOX") -> Optional[str]:
        """Return the current UIDVALIDITY for a mailbox.

        Selects the folder and parses the UIDVALIDITY from the SELECT
        response. Used to detect UIDVALIDITY changes that invalidate
        previously cached UIDs.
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

        if typ != "OK" or not data:
            return None
        # data[0] is like b"123 (UIDVALIDITY 98765)"
        raw = data[0]
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        match = re.search(r"UIDVALIDITY\s+(\S+)", raw)
        if match:
            return match.group(1)
        return None

    def _message_to_metadata(self, msg) -> EmailMetadata:
        """Convert an imap-tools MailMessage to EmailMetadata."""
        headers = getattr(msg, "headers", {}) or {}
        message_id = None
        if isinstance(headers, dict):
            message_id = headers.get("Message-ID") or headers.get("Message-Id")
        if not message_id:
            message_id = getattr(msg, "message_id", None)

        return EmailMetadata(
            uid=getattr(msg, "uid", "") or "",
            message_id=message_id,
            sender=getattr(msg, "from_", None),
            recipient=getattr(msg, "to", None),
            subject=getattr(msg, "subject", None),
            date=getattr(msg, "date_str", None)
            or (getattr(msg, "date", None).isoformat() if getattr(msg, "date", None) else None),
            read=("\\Seen" in (getattr(msg, "flags", []) or [])),
        )
