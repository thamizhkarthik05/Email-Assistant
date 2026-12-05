"""Deduplication service for MailMind AI.

Deterministic duplicate detection for processed emails.

Primary identity: (account_id, mailbox, uid_validity, uid).
Secondary identity: Message-ID (used as a signal only; never assumed
globally reliable).

An identical email should not create duplicate database records when
processed repeatedly. UIDVALIDITY changes reset the identity space.
"""

import logging
from typing import Optional

from app.database.repositories.email_repository import EmailRepository

logger = logging.getLogger("mailmind.email.deduplication")


class DeduplicationResult:
    """Outcome of a dedup check."""

    def __init__(
        self,
        *,
        should_process: bool,
        reason: str,
        existing_email_id: Optional[int] = None,
    ) -> None:
        self.should_process = should_process
        self.reason = reason
        self.existing_email_id = existing_email_id


class DeduplicationService:
    """Deterministic duplicate detection."""

    def __init__(self, email_repository: EmailRepository) -> None:
        self.email_repo = email_repository

    def check(
        self,
        session,
        *,
        account_id: str,
        mailbox: str,
        uid_validity: Optional[str],
        uid: str,
        message_id: Optional[str],
    ) -> DeduplicationResult:
        """Decide whether an email should be processed or skipped.

        Returns:
            should_process=True: email is new; safe to insert.
            should_process=False: email is a duplicate; skip insertion.
        """
        # Primary identity: (account, mailbox, uid_validity, uid).
        existing = self.email_repo.get_email_by_uid(
            session, account_id, mailbox, uid_validity, uid
        )
        if existing is not None:
            logger.debug(
                "Duplicate UID detected: account=%s mailbox=%s uid=%s",
                account_id, mailbox, uid,
            )
            return DeduplicationResult(
                should_process=False,
                reason="duplicate_uid",
                existing_email_id=existing.id,
            )

        # Secondary identity: Message-ID signal. A matching Message-ID on a
        # different UID is a possible duplicate but not conclusive; we still
        # process the new UID but log it for awareness.
        if message_id:
            msg_id_match = self.email_repo.get_email_by_message_id(session, message_id)
            if msg_id_match is not None:
                logger.info(
                    "Possible duplicate Message-ID: %s (existing uid=%s, new uid=%s)",
                    message_id, msg_id_match.uid, uid,
                )

        return DeduplicationResult(should_process=True, reason="new")
