"""Incremental email synchronization service for MailMind AI.

Orchestrates the full processing pipeline:

1. Read existing synchronization state.
2. Connect through the existing IMAP service.
3. Detect UIDVALIDITY changes (UIDs invalidated).
4. Identify new message UIDs.
5. Fetch emails in batches (headers + raw content).
6. Parse MIME content.
7. Extract structured information (headers, bodies, attachments, thread).
8. Normalize into structured Pydantic models.
9. Detect duplicates.
10. Persist processed emails and attachment metadata.
11. Update synchronization state.
12. Disconnect safely.

Designed for a single-user local application. Synchronization is
triggered explicitly (no automatic background sync).
"""

import logging
import os
import platform
import struct
import time
from typing import List, Optional

from app.database.session import session_scope
from app.services.email.email_account_service import email_account_service
from app.services.email.email_exceptions import (
    EmailAuthenticationError,
    EmailConnectionError,
    IMAPConnectionError,
)
from app.services.email.imap_service import IMAPService
from app.services.email_processing.attachment_processor import (
    AttachmentInfo,
    extract_attachments,
)
from app.services.email_processing.body_extractor import ExtractedBodies, extract_bodies
from app.services.email_processing.deduplication_service import DeduplicationService
from app.services.email_processing.email_fetcher import EmailFetcher
from app.services.email_processing.email_normalizer import normalize_email
from app.services.email_processing.header_extractor import extract_all_headers
from app.services.email_processing.mime_parser import ParsedEmail, parse_email
from app.services.email_processing.thread_processor import (
    extract_thread_relationships,
)

from app.database.repositories import (
    AttachmentRepository,
    EmailRepository,
    SyncRepository,
)
from app.schemas.email_sync import SyncResult

logger = logging.getLogger("mailmind.email.sync")


def _is_windows() -> bool:
    """Return True if running on Windows."""
    return platform.system() == "Windows"


# Platform-specific lock implementation
if _is_windows():
    import msvcrt

    # Windows lock constants
    LK_NBLCK = 2  # Non-blocking exclusive lock
    LK_UNLCK = 4  # Unlock
else:
    import fcntl


class SyncLock:
    """Cross-platform file-based per-account-per-mailbox synchronization lock.

    Provides locking on both Windows and Unix/Linux using the appropriate
    system API. On Windows uses msvcrt.locking() with non-blocking LK_NBLCK;
    on Unix uses fcntl.flock() with LOCK_EX | LOCK_NB.

    Lock file location: ~/.mailmind_locks/{account_id}_{mailbox}.lock
    The lock directory is created automatically if it does not exist.
    The lock file persists across releases; only the OS-level lock is
    released, so that other processes can open the same file and operate
    on the same logical lock.

    Lifetime invariants:
    - Lock file path is stable (same account+mailbox -> same file path).
    - Acquire: opens the file (creating if needed), attempts OS lock.
      On contention immediately returns False (non-blocking).
    - Release: releases the OS lock, does NOT delete the file,
      keeps the file handle valid for potential re-acquire.
    - Re-acquire: opens the existing file and re-attempts OS lock.
    - No two processes should rely on delete+recreate of the lock file;
      the file is a stable handle for the OS lock.
    """

    _lock_dir: str = os.path.expanduser("~/.mailmind_locks")

    def __init__(self, account_id: str, mailbox: str = "INBOX") -> None:
        self.account_id = account_id
        self.mailbox = mailbox
        # Sanitize the lock filename - replace problematic characters
        safe_account = account_id.replace("/", "_").replace("\\", "_").replace(":", "_")
        safe_mailbox = mailbox.replace("/", "_").replace("\\", "_").replace(":", "_")
        self.lock_path = os.path.join(
            self._lock_dir,
            f"{safe_account}_{safe_mailbox}.lock",
        )
        self._lock_fd: Optional[int] = None
        self._owns_fd = False

    @classmethod
    def _ensure_lock_dir(cls) -> None:
        """Ensure the lock directory exists (cross-platform, once per process)."""
        if not os.path.exists(cls._lock_dir):
            try:
                os.makedirs(cls._lock_dir, exist_ok=True)
            except OSError:
                pass

    def acquire(self, timeout: float = 30.0) -> bool:
        """Attempt to acquire the lock.

        Returns ``True`` if the lock was acquired, ``False`` if the
        lock is already held by another process (non-blocking on both
        Windows and Unix).  The *timeout* argument is accepted for API
        compatibility but has no effect; contention is always immediate.

        On Windows: uses msvcrt.locking() with LK_NBLCK — contention
        is detected immediately without waiting.

        On Unix: uses fcntl.flock() with LOCK_EX | LOCK_NB — same
        semantics, immediate failure on contention.

        The sync() caller will return sync_status="syncing" if the
        lock is already held.
        """
        # Ensure lock directory exists (once per process)
        if not hasattr(SyncLock, "_lock_dir_initialized"):
            SyncLock._ensure_lock_dir()
            SyncLock._lock_dir_initialized = True

        try:
            if _is_windows():
                return self._acquire_windows()
            else:
                return self._acquire_unix()
        except Exception:
            return False

    def _acquire_windows(self) -> bool:
        """Acquire lock using Windows msvcrt.locking() — non-blocking.

        Uses LK_NBLCK so that contention is detected immediately without
        waiting or retries.  The sync() caller will return
        sync_status="syncing" if the lock is already held.
        """
        try:
            # Create/open the lock file
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o644)
            self._lock_fd = fd
            self._owns_fd = True

            # Non-blocking exclusive lock — fails immediately if held
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            except (OSError, msvcrt.error):
                # Lock is held by another process — do not wait
                try:
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except Exception:
                    pass
                os.close(fd)
                self._lock_fd = None
                self._owns_fd = False
                return False

            # Lock acquired — record our PID so the lock holder is identifiable
            pid_bytes = struct.pack("<I", os.getpid())
            os.write(fd, pid_bytes)
            os.lseek(fd, 0, os.SEEK_SET)
            return True

        except Exception:
            if self._lock_fd is not None and self._owns_fd:
                try:
                    msvcrt.locking(self._lock_fd, msvcrt.LK_UNLCK, 1)
                    os.close(self._lock_fd)
                except Exception:
                    pass
            self._lock_fd = None
            self._owns_fd = False
            return False

    def _acquire_unix(self) -> bool:
        """Acquire lock using fcntl.flock() on Unix — non-blocking.

        Uses LOCK_EX | LOCK_NB so that contention is detected immediately
        without waiting or retries.
        """
        try:
            # Ensure lock directory exists
            if not os.path.exists(self._lock_dir):
                os.makedirs(self._lock_dir, exist_ok=True)

            self._lock_fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o644)
            self._owns_fd = True

            # Non-blocking exclusive lock — fails immediately if held
            try:
                fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except (IOError, OSError):
                # Lock is held by another process — do not wait
                try:
                    fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
                except Exception:
                    pass
                os.close(self._lock_fd)
                self._lock_fd = None
                self._owns_fd = False
                return False

            # Lock acquired — record our PID so the lock holder is identifiable
            pid_bytes = struct.pack("<I", os.getpid())
            os.lseek(self._lock_fd, 0, os.SEEK_SET)
            os.write(self._lock_fd, pid_bytes)
            os.lseek(self._lock_fd, 0, os.SEEK_SET)
            return True

        except Exception:
            if self._lock_fd is not None and self._owns_fd:
                try:
                    fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
                    os.close(self._lock_fd)
                except Exception:
                    pass
            self._lock_fd = None
            self._owns_fd = False
            return False

    def release(self) -> None:
        """Release the lock.

        Releases the operating-system file lock but does NOT delete the
        lock file.  Keeping the file stable prevents two processes from
        interleaved creation/deletion of lock files for the same logical
        mailbox.  A subsequent acquire() will re-lock the existing file.

        The file handle is closed after the lock is released so that the
        fd is not leaked across operations.
        """
        if self._lock_fd is not None and self._owns_fd:
            try:
                if _is_windows():
                    msvcrt.locking(self._lock_fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
                os.close(self._lock_fd)
            except Exception:
                pass
            self._lock_fd = None
            self._owns_fd = False
        # NOTE: do NOT remove self.lock_path.  The file persists so that
        # other processes can open the same file and operate on the same
        # OS-level lock.  Deleting + recreating would give two processes
        # separate file handles for the same logical lock.


class SyncService:
    """Incremental email synchronization orchestrator."""

    def __init__(
        self,
        *,
        email_repository: EmailRepository,
        attachment_repository: AttachmentRepository,
        sync_repository: SyncRepository,
        deduplication_service: DeduplicationService,
        email_account_service=email_account_service,
    ) -> None:
        self.email_repo = email_repository
        self.attachment_repo = attachment_repository
        self.sync_repo = sync_repository
        self.dedup = deduplication_service
        self.email_account_service = email_account_service

    # ------------------------------------------------------------------ #
    # Entry point
    # ------------------------------------------------------------------ #
    def sync(
        self,
        *,
        account_id: str,
        mailbox: str = "INBOX",
        batch_size: int = 50,
    ) -> SyncResult:
        """Synchronize one account/mailbox incrementally.

        Returns a :class:`SyncResult`. On failure the sync state is
        marked ``failed`` and a result (not an exception) is returned,
        so callers can decide whether to retry.

        If a synchronization operation is already in progress for the
        same account and mailbox, a result with ``sync_status``
        ``"syncing"`` is returned immediately without attempting another
        sync.
        """
        # Acquire per-account-per-mailbox lock to prevent concurrent sync.
        lock = SyncLock(account_id, mailbox)
        lock_acquired = lock.acquire()
        if not lock_acquired:
            return SyncResult(
                account_id=account_id,
                mailbox=mailbox,
                sync_status="syncing",
                error_message="Synchronization already in progress for this account/mailbox.",
            )

        # Ensure lock is released regardless of outcome.
        try:
            return self._sync_impl(
                account_id=account_id,
                mailbox=mailbox,
                batch_size=batch_size,
                lock=lock,
            )
        finally:
            lock.release()

    def _sync_impl(
        self,
        *,
        account_id: str,
        mailbox: str = "INBOX",
        batch_size: int = 50,
        lock: SyncLock,
    ) -> SyncResult:
        """Internal sync implementation with lock already held."""
        config = self.email_account_service.get_imap_config()
        if not config:
            return SyncResult(
                account_id=account_id,
                mailbox=mailbox,
                sync_status="failed",
                error_message="No email account configured.",
            )

        imap_service = IMAPService(
            email_address=config["email_address"],
            password=config["password"],
            imap_host=config["imap_host"],
            imap_port=config["imap_port"],
            imap_security=config.get("imap_security", "SSL"),
            username=config.get("username"),
        )
        fetcher = EmailFetcher(imap_service)

        messages_found = 0
        messages_new = 0
        messages_skipped = 0

        try:
            imap_service.connect()

            with session_scope() as session:
                # Existing sync state.
                sync_state = self.sync_repo.get_sync_state(
                    session, account_id, mailbox
                )

                raw_uid_validity = imap_service.get_uid_validity(mailbox)
                current_uid_validity = (
                    str(raw_uid_validity) if raw_uid_validity is not None else None
                )

                # UIDVALIDITY change: UIDs are no longer valid. Log it;
                # the dedup layer (account+mailbox+uid_validity+uid) will
                # treat messages under the new validity as new.
                if sync_state and sync_state.uid_validity and sync_state.uid_validity != current_uid_validity:
                    logger.warning(
                        "UIDVALIDITY changed for account=%s mailbox=%s "
                        "(old=%s new=%s)",
                        account_id, mailbox, sync_state.uid_validity,
                        current_uid_validity,
                    )

                # Fetch recent UIDs (headers only; no full mailbox rescan).
                uid_list = fetcher.list_recent_uids(
                    limit=batch_size * 2, mark_seen=False
                )
                messages_found = len(uid_list)

                # Identify which UIDs are new (dedup on primary identity).
                uids_to_process: List[str] = []
                verified_uids: set[str] = set()
                for uid in uid_list:
                    dedup = self.dedup.check(
                        session,
                        account_id=account_id,
                        mailbox=mailbox,
                        uid_validity=current_uid_validity or "",
                        uid=uid,
                        message_id=None,
                    )
                    if dedup.should_process:
                        uids_to_process.append(uid)
                    else:
                        messages_skipped += 1
                        verified_uids.add(uid)

                # Process new UIDs in bounded batches.
                for batch_start in range(0, len(uids_to_process), batch_size):
                    batch = uids_to_process[batch_start:batch_start + batch_size]
                    # Set candidate UIDs per batch so each IMAP fetch is strictly
                    # bounded to at most batch_size UIDs and cache resets per batch.
                    imap_service._set_candidate_uids(batch)
                    for uid in batch:
                        try:
                            result = self._process_one(
                                session=session,
                                account_id=account_id,
                                mailbox=mailbox,
                                uid=uid,
                                current_uid_validity=current_uid_validity,
                                fetcher=fetcher,
                            )
                            if result == 'new':
                                messages_new += 1
                                verified_uids.add(uid)
                            elif result == 'duplicate':
                                verified_uids.add(uid)
                        except EmailAuthenticationError:
                            # Permanent: surface immediately.
                            raise
                        except (EmailConnectionError, IMAPConnectionError) as exc:
                            # Transient: mark failed and re-raise for retry.
                            self.sync_repo.mark_sync_failed(
                                session, account_id, mailbox, str(exc)
                            )
                            raise
                        except Exception as exc:  # per-message failure
                            logger.warning("Failed to process uid=%s: %s", uid, exc)
                            messages_skipped += 1

                # Advance checkpoint contiguously across the ordered uid_list,
                # stopping at the first UID not verified as processed or duplicate.
                last_uid = None
                if uid_list:
                    for uid in uid_list:
                        if uid in verified_uids:
                            last_uid = uid
                        else:
                            break
                elif (
                    sync_state
                    and sync_state.uid_validity == current_uid_validity
                    and sync_state.last_processed_uid
                ):
                    last_uid = sync_state.last_processed_uid

                self.sync_repo.mark_sync_completed(
                    session,
                    account_id=account_id,
                    mailbox=mailbox,
                    uid_validity=current_uid_validity,
                    last_processed_uid=last_uid,
                )

        except EmailAuthenticationError as exc:
            logger.error("Sync authentication failed: %s", exc)
            return SyncResult(
                account_id=account_id,
                mailbox=mailbox,
                messages_found=messages_found,
                messages_new=messages_new,
                messages_skipped=messages_skipped,
                sync_status="failed",
                error_message="Authentication failed.",
            )
        except Exception as exc:
            logger.error("Sync failed: %s", exc)
            return SyncResult(
                account_id=account_id,
                mailbox=mailbox,
                messages_found=messages_found,
                messages_new=messages_new,
                messages_skipped=messages_skipped,
                sync_status="failed",
                error_message=str(exc),
            )

        return SyncResult(
            account_id=account_id,
            mailbox=mailbox,
            messages_found=messages_found,
            messages_new=messages_new,
            messages_skipped=messages_skipped,
            sync_status="completed",
        )

    # ------------------------------------------------------------------ #
    # Per-message processing
    # ------------------------------------------------------------------ #
    def _process_one(
        self,
        session,
        *,
        account_id: str,
        mailbox: str,
        uid: str,
        current_uid_validity: Optional[str],
        fetcher: EmailFetcher,
    ) -> Optional[str]:
        """Process a single message end-to-end and persist it.

        Returns:
            'new' - a new email record was inserted
            'duplicate' - an existing record was confirmed (updated in place)
            None - fetch returned raw is None; processing did not complete
        """
        raw = fetcher.fetch_raw_message(uid)
        if raw is None:
            return None

        parsed: ParsedEmail = parse_email(raw)
        headers = extract_all_headers(parsed.message)
        message_id = headers.get("message_id")

        # Secondary dedup signal (Message-ID) is only informational;
        # primary identity (uid_validity+uid) gates insertion.
        if message_id:
            self.dedup.check(
                session,
                account_id=account_id,
                mailbox=mailbox,
                uid_validity=current_uid_validity or "",
                uid=uid,
                message_id=message_id,
            )

        bodies: ExtractedBodies = extract_bodies(parsed)
        attachment_infos: List[AttachmentInfo] = extract_attachments(parsed)
        thread_info = extract_thread_relationships(
            message_id=message_id,
            in_reply_to=headers.get("in_reply_to"),
            references=headers.get("references") or [],
            subject=headers.get("subject"),
            sender_email=headers.get("sender_email"),
        )

        email_model = normalize_email(
            parsed_email=parsed,
            headers=headers,
            bodies=bodies,
            attachments=attachment_infos,
            thread_info=thread_info,
            account_id=account_id,
            mailbox=mailbox,
            uid=uid,
            uid_validity=current_uid_validity,
            is_read=False,
        )

        # Determine if this is a new email or an existing duplicate
        # by checking the database before the idempotent insert/update.
        already_exists = self.email_repo.get_email_by_uid(
            session,
            account_id=account_id,
            mailbox=mailbox,
            uid_validity=current_uid_validity,
            uid=uid,
        ) is not None

        saved = self.email_repo.save_processed_email(
            session,
            account_id=account_id,
            mailbox=mailbox,
            uid=uid,
            uid_validity=current_uid_validity,
            message_id=email_model.message_id,
            in_reply_to=email_model.in_reply_to,
            references=email_model.references or None,
            subject=email_model.subject,
            sender_name=email_model.sender_name,
            sender_email=email_model.sender_email,
            to_recipients=None,  # JSON-serialized in repository
            cc_recipients=None,
            bcc_recipients=None,
            reply_to=email_model.reply_to,
            received_at=email_model.received_at,
            sent_at=email_model.sent_at,
            text_body=email_model.text_body,
            html_body=email_model.html_body,
            normalized_text_body=email_model.normalized_text_body,
            body_content_type=email_model.body_content_type,
            is_read=email_model.is_read,
            has_attachments=email_model.has_attachments,
            thread_id=email_model.thread_id,
        )

        # Persist attachment metadata.
        for position, att in enumerate(attachment_infos):
            self.attachment_repo.save_attachment(
                session,
                email_id=saved.id,
                filename=att.filename,
                content_type=att.content_type,
                disposition=att.disposition,
                size_bytes=att.size_bytes,
                content_id=att.content_id,
                is_inline=att.is_inline,
                position=position,
            )

        if already_exists:
            return 'duplicate'
        return 'new'