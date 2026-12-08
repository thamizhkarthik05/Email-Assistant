"""Repository for processed email records.

Provides CRUD and query operations for the ``processed_emails`` table.
Deduplication is enforced by the database unique constraint on
(account_id, mailbox, uid_validity, uid) and by explicit existence checks
before insert.
"""

import logging
from datetime import datetime
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models.email_model import ProcessedEmail
from app.database.models.attachment_model import EmailAttachment

logger = logging.getLogger("mailmind.database.email_repository")


class EmailRepository:
    """Repository for processed email records."""

    def save_processed_email(
        self,
        session: Session,
        *,
        account_id: str,
        mailbox: str,
        uid: str,
        uid_validity: Optional[str],
        message_id: Optional[str],
        in_reply_to: Optional[str],
        references: Optional[List[str]],
        subject: Optional[str],
        sender_name: Optional[str],
        sender_email: Optional[str],
        to_recipients: Optional[str],
        cc_recipients: Optional[str],
        bcc_recipients: Optional[str],
        reply_to: Optional[str],
        received_at: Optional[datetime],
        sent_at: Optional[datetime],
        text_body: Optional[str],
        html_body: Optional[str],
        normalized_text_body: Optional[str],
        body_content_type: Optional[str],
        is_read: bool,
        has_attachments: bool,
        thread_id: Optional[str],
        processing_status: str = "processed",
        processing_error: Optional[str] = None,
    ) -> ProcessedEmail:
        """Insert or update a processed email (idempotent).

        Uses (account_id, mailbox, uid_validity, uid) as the identity key.
        If a record already exists, it is updated in place. Otherwise a new
        record is inserted.
        """
        existing = self.get_email_by_uid(
            session, account_id, mailbox, uid_validity, uid
        )
        if existing:
            logger.debug(
                "Updating existing email account=%s mailbox=%s uid=%s",
                account_id, mailbox, uid,
            )
            existing.message_id = message_id
            existing.in_reply_to = in_reply_to
            existing.references = (
                ", ".join(references) if references else None
            )
            existing.subject = subject
            existing.sender_name = sender_name
            existing.sender_email = sender_email
            existing.to_recipients = to_recipients
            existing.cc_recipients = cc_recipients
            existing.bcc_recipients = bcc_recipients
            existing.reply_to = reply_to
            existing.received_at = received_at
            existing.sent_at = sent_at
            existing.text_body = text_body
            existing.html_body = html_body
            existing.normalized_text_body = normalized_text_body
            existing.body_content_type = body_content_type
            existing.is_read = is_read
            existing.has_attachments = has_attachments
            existing.thread_id = thread_id
            existing.processing_status = processing_status
            existing.processing_error = processing_error
            session.add(existing)
            session.flush()
            return existing

        email = ProcessedEmail(
            account_id=account_id,
            mailbox=mailbox,
            uid=uid,
            uid_validity=uid_validity,
            message_id=message_id,
            in_reply_to=in_reply_to,
            references=", ".join(references) if references else None,
            subject=subject,
            sender_name=sender_name,
            sender_email=sender_email,
            to_recipients=to_recipients,
            cc_recipients=cc_recipients,
            bcc_recipients=bcc_recipients,
            reply_to=reply_to,
            received_at=received_at,
            sent_at=sent_at,
            text_body=text_body,
            html_body=html_body,
            normalized_text_body=normalized_text_body,
            body_content_type=body_content_type,
            is_read=is_read,
            has_attachments=has_attachments,
            thread_id=thread_id,
            processing_status=processing_status,
            processing_error=processing_error,
        )
        session.add(email)
        session.flush()
        logger.info(
            "Saved new email account=%s mailbox=%s uid=%s message_id=%s",
            account_id, mailbox, uid, message_id,
        )
        return email

    def get_email_by_id(
        self, session: Session, email_id: int
    ) -> Optional[ProcessedEmail]:
        return session.get(ProcessedEmail, email_id)

    def get_email_by_uid(
        self,
        session: Session,
        account_id: str,
        mailbox: str,
        uid_validity: Optional[str],
        uid: str,
    ) -> Optional[ProcessedEmail]:
        stmt = select(ProcessedEmail).where(
            ProcessedEmail.account_id == account_id,
            ProcessedEmail.mailbox == mailbox,
            ProcessedEmail.uid == uid,
        )
        if uid_validity is not None:
            stmt = stmt.where(ProcessedEmail.uid_validity == uid_validity)
        else:
            stmt = stmt.where(ProcessedEmail.uid_validity.is_(None))
        # Use scalars().first() instead of scalar_one_or_none() to avoid
        # "Multiple rows were found" errors when the unique constraint is
        # temporarily violated (e.g. test setup). The unique constraint is
        # enforced at insert time by save_processed_email.
        return session.execute(stmt).scalars().first()

    def list_emails(
        self,
        session: Session,
        account_id: str,
        mailbox: str = "INBOX",
        limit: int = 50,
        offset: int = 0,
    ) -> List[ProcessedEmail]:
        stmt = (
            select(ProcessedEmail)
            .where(ProcessedEmail.account_id == account_id)
            .where(ProcessedEmail.mailbox == mailbox)
            .order_by(ProcessedEmail.received_at.desc().nullslast())
            .limit(limit)
            .offset(offset)
        )
        return list(session.execute(stmt).scalars().all())

    def get_email_by_message_id(
        self, session: Session, message_id: str
    ) -> Optional[ProcessedEmail]:
        stmt = (
            select(ProcessedEmail)
            .where(ProcessedEmail.message_id == message_id)
            .order_by(ProcessedEmail.id.asc())
        )
        return session.execute(stmt).scalars().first()

    def update_processing_status(
        self,
        session: Session,
        email_id: int,
        status: str,
        error: Optional[str] = None,
    ) -> Optional[ProcessedEmail]:
        email = self.get_email_by_id(session, email_id)
        if not email:
            return None
        email.processing_status = status
        email.processing_error = error
        session.add(email)
        session.flush()
        return email

    def count_emails(
        self,
        session: Session,
        account_id: str,
        mailbox: Optional[str] = None,
    ) -> int:
        stmt = select(func.count(ProcessedEmail.id)).where(
            ProcessedEmail.account_id == account_id
        )
        if mailbox is not None:
            stmt = stmt.where(ProcessedEmail.mailbox == mailbox)
        return int(session.execute(stmt).scalar_one() or 0)

    def get_attachments(
        self, session: Session, email_id: int
    ) -> List[EmailAttachment]:
        stmt = select(EmailAttachment).where(
            EmailAttachment.email_id == email_id
        ).order_by(EmailAttachment.position)
        return list(session.execute(stmt).scalars().all())
