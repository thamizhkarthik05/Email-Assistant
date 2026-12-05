"""Email thread relationship processing for MailMind AI.

Computes thread relationships from Message-ID / In-Reply-To / References
headers. Does not rely on subject similarity alone (subjects can be
coincidentally similar or modified).

Advanced semantic thread understanding belongs to later AI phases.
"""

import hashlib
import logging
from typing import List, Optional, Tuple

logger = logging.getLogger("mailmind.email.thread_processor")


def _stable_fallback_thread_id(subject: Optional[str],
                               sender_email: Optional[str]) -> str:
    """Deterministic thread id when no reference headers are present.

    Based on subject + sender so that messages from the same conversation
    (by subject/sender) share a thread id, without claiming correctness.
    """
    key = f"{(subject or '').strip().lower()}|{(sender_email or '').strip().lower()}"
    return "thread:" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def compute_thread_id(message_id: Optional[str],
                      in_reply_to: Optional[str],
                      references: List[str],
                      subject: Optional[str] = None,
                      sender_email: Optional[str] = None) -> Optional[str]:
    """Compute a stable thread identifier.

    Strategy (in priority order):
    1. First References value (the thread root).
    2. In-Reply-To value (the parent message).
    3. Message-ID (this message starts its own thread).
    4. Hash of subject + sender (best-effort grouping).

    Returns None if absolutely no identifying information is available.
    """
    if references:
        return references[0]
    if in_reply_to:
        return in_reply_to
    if message_id:
        return message_id
    if subject or sender_email:
        return _stable_fallback_thread_id(subject, sender_email)
    return None


def extract_thread_relationships(
    message_id: Optional[str],
    in_reply_to: Optional[str],
    references: List[str],
    subject: Optional[str] = None,
    sender_email: Optional[str] = None,
) -> dict:
    """Return a dict of thread relationship fields.

    Keys:
    - thread_id: stable thread identifier
    - parent_message_id: the In-Reply-To target, if any
    - latest_message_id: this message's Message-ID, if any
    - message_ids: all known message IDs in the thread (deduped)
    """
    thread_id = compute_thread_id(
        message_id, in_reply_to, references, subject, sender_email
    )

    message_ids: List[str] = []
    for mid in ([message_id] if message_id else []) + list(references) + \
               ([in_reply_to] if in_reply_to else []):
        if mid and mid not in message_ids:
            message_ids.append(mid)

    return {
        "thread_id": thread_id,
        "parent_message_id": in_reply_to,
        "latest_message_id": message_id,
        "message_ids": message_ids,
    }


def normalize_thread_id(thread_id: Optional[str]) -> Optional[str]:
    """Normalize a thread id for storage/comparison."""
    if not thread_id:
        return None
    return thread_id.strip()
