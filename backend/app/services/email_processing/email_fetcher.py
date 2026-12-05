"""Email fetching layer for MailMind AI Phase 3.

Thin wrapper around the existing Phase 2 IMAPService. Provides UID-based
message listing and raw RFC822 retrieval for the processing pipeline.

Does not modify Phase 2 IMAPService behavior; adds a raw-message fetch
capability needed for MIME parsing.
"""

import logging
from typing import List, Optional

from app.services.email.email_exceptions import IMAPConnectionError
from app.services.email.imap_service import IMAPService
from app.schemas.email import EmailMetadata

logger = logging.getLogger("mailmind.email.fetcher")


class EmailFetcher:
    """Fetches email UIDs and raw message content via IMAP."""

    def __init__(self, imap_service: IMAPService) -> None:
        self.imap_service = imap_service

    def list_recent_uids(
        self, limit: int = 50, mark_seen: bool = False
    ) -> List[str]:
        """Return recent message UIDs from the selected folder.

        Uses the existing IMAPService.fetch_recent (headers only) so the
        full mailbox is not downloaded.
        """
        if not self.imap_service.is_connected():
            raise IMAPConnectionError(
                "IMAP session is not open",
                code="not_connected",
            )
        metadata = self.imap_service.fetch_recent(limit=limit, mark_seen=mark_seen)
        return [m.uid for m in metadata if m.uid]

    def fetch_raw_message(self, uid: str) -> Optional[bytes]:
        """Return raw RFC822 bytes for a message UID, or None if not found."""
        return self.imap_service.fetch_message_raw(uid)

    def get_metadata(self, uid: str) -> Optional[EmailMetadata]:
        """Return metadata for a single message UID."""
        try:
            return self.imap_service.get_message_metadata(uid)
        except Exception as exc:
            logger.warning("Failed to get metadata for %s: %s", uid, exc)
            return None
