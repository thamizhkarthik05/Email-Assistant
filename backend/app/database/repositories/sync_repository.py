"""Repository for synchronization state."""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.sync_state_model import SyncState

logger = logging.getLogger("mailmind.database.sync_repository")


class SyncRepository:
    """Repository for per-account/mailbox synchronization state."""

    def get_sync_state(
        self, session: Session, account_id: str, mailbox: str
    ) -> Optional[SyncState]:
        stmt = select(SyncState).where(
            SyncState.account_id == account_id,
            SyncState.mailbox == mailbox,
        )
        return session.execute(stmt).scalar_one_or_none()

    def save_sync_state(
        self,
        session: Session,
        *,
        account_id: str,
        mailbox: str,
        uid_validity: Optional[str] = None,
        last_processed_uid: Optional[str] = None,
        last_sync_at: Optional[datetime] = None,
        sync_status: str = "idle",
        error_message: Optional[str] = None,
    ) -> SyncState:
        existing = self.get_sync_state(session, account_id, mailbox)
        if existing:
            existing.uid_validity = uid_validity
            existing.last_processed_uid = last_processed_uid
            existing.last_sync_at = last_sync_at
            existing.sync_status = sync_status
            existing.error_message = error_message
            session.add(existing)
            session.flush()
            return existing

        state = SyncState(
            account_id=account_id,
            mailbox=mailbox,
            uid_validity=uid_validity,
            last_processed_uid=last_processed_uid,
            last_sync_at=last_sync_at,
            sync_status=sync_status,
            error_message=error_message,
        )
        session.add(state)
        session.flush()
        return state

    def mark_sync_started(
        self, session: Session, account_id: str, mailbox: str
    ) -> SyncState:
        return self.save_sync_state(
            session,
            account_id=account_id,
            mailbox=mailbox,
            sync_status="syncing",
        )

    def mark_sync_completed(
        self,
        session: Session,
        account_id: str,
        mailbox: str,
        uid_validity: Optional[str] = None,
        last_processed_uid: Optional[str] = None,
    ) -> SyncState:
        return self.save_sync_state(
            session,
            account_id=account_id,
            mailbox=mailbox,
            uid_validity=uid_validity,
            last_processed_uid=last_processed_uid,
            last_sync_at=datetime.utcnow(),
            sync_status="completed",
            error_message=None,
        )

    def mark_sync_failed(
        self,
        session: Session,
        account_id: str,
        mailbox: str,
        error_message: str,
    ) -> SyncState:
        return self.save_sync_state(
            session,
            account_id=account_id,
            mailbox=mailbox,
            sync_status="failed",
            error_message=error_message,
        )
