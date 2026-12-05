"""Repository for email attachment metadata."""

import logging
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.attachment_model import EmailAttachment

logger = logging.getLogger("mailmind.database.attachment_repository")


class AttachmentRepository:
    """Repository for email attachment metadata records."""

    def save_attachment(
        self,
        session: Session,
        *,
        email_id: int,
        filename: str,
        content_type: Optional[str],
        disposition: Optional[str],
        size_bytes: Optional[int],
        content_id: Optional[str],
        is_inline: bool,
        position: int,
    ) -> EmailAttachment:
        attachment = EmailAttachment(
            email_id=email_id,
            filename=filename,
            content_type=content_type,
            disposition=disposition,
            size_bytes=size_bytes,
            content_id=content_id,
            is_inline=is_inline,
            position=position,
        )
        session.add(attachment)
        session.flush()
        return attachment

    def get_attachment_by_id(
        self, session: Session, attachment_id: int
    ) -> Optional[EmailAttachment]:
        return session.get(EmailAttachment, attachment_id)

    def get_attachments_for_email(
        self, session: Session, email_id: int
    ) -> List[EmailAttachment]:
        stmt = select(EmailAttachment).where(
            EmailAttachment.email_id == email_id
        ).order_by(EmailAttachment.position)
        return list(session.execute(stmt).scalars().all())

    def delete_attachments_for_email(
        self, session: Session, email_id: int
    ) -> int:
        stmt = select(EmailAttachment).where(
            EmailAttachment.email_id == email_id
        )
        attachments = list(session.execute(stmt).scalars().all())
        for attachment in attachments:
            session.delete(attachment)
        session.flush()
        return len(attachments)
