"""Attachment metadata extraction for MailMind AI.

Extracts attachment metadata from a parsed MIME message without storing
or executing attachment binaries. Filenames are treated as untrusted
input and are sanitized to prevent path traversal.

Initial supported attachment types (for metadata recognition only;
no content extraction is performed in this phase):

- PDF, DOCX, DOC, XLSX, XLS, CSV, TXT, PNG, JPG/JPEG, ZIP

Security:
- Never execute attachments.
- Never automatically open attachments.
- Sanitize filenames before any future disk storage.
- Enforce configurable attachment size limits.
- Do not extract ZIP archives automatically.
"""

import logging
import os
from typing import List, Optional

from app.services.email_processing.mime_parser import EmailPart, ParsedEmail

logger = logging.getLogger("mailmind.email.attachment_processor")

# Default maximum attachment size: 25 MB.
DEFAULT_MAX_ATTACHMENT_SIZE = 25 * 1024 * 1024

# Extension -> category map for metadata recognition.
_EXTENSION_CATEGORIES = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".doc": "doc",
    ".xlsx": "xlsx",
    ".xls": "xls",
    ".csv": "csv",
    ".txt": "txt",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".zip": "zip",
}


class AttachmentInfo:
    """Metadata for a single attachment (no binary content)."""

    def __init__(
        self,
        *,
        filename: str,
        content_type: Optional[str],
        disposition: str,
        size_bytes: Optional[int],
        content_id: Optional[str],
        is_inline: bool,
        position: int,
        content_type_category: Optional[str],
        is_supported_type: bool,
        oversized: bool,
    ) -> None:
        self.filename = filename
        self.content_type = content_type
        self.disposition = disposition
        self.size_bytes = size_bytes
        self.content_id = content_id
        self.is_inline = is_inline
        self.position = position
        self.content_type_category = content_type_category
        self.is_supported_type = is_supported_type
        self.oversized = oversized


def _sanitize_filename(filename: Optional[str]) -> str:
    """Sanitize a filename to prevent path traversal and unsafe names.

    Returns a safe basename. If the result is empty, returns
    ``"unnamed-attachment"``.
    """
    if not filename:
        return "unnamed-attachment"
    # Decode is handled upstream in mime_parser._sanitize_filename;
    # here we enforce path-safety and length limits.
    basename = filename.replace("\\", "/").split("/")[-1]
    basename = basename.lstrip(".")
    # Remove control characters.
    basename = "".join(ch for ch in basename if ord(ch) >= 32)
    # Limit length.
    if len(basename) > 200:
        name, ext = os.path.splitext(basename)
        basename = name[:180] + ext[:20]
    return basename or "unnamed-attachment"


def _category_for_filename(filename: str) -> Optional[str]:
    _, ext = os.path.splitext(filename)
    return _EXTENSION_CATEGORIES.get(ext.lower())


def _is_supported_category(category: Optional[str]) -> bool:
    return category in (
        "pdf", "docx", "doc", "xlsx", "xls", "csv", "txt", "image", "zip",
    )


def extract_attachments(
    parsed_email: ParsedEmail,
    *,
    max_attachment_size: int = DEFAULT_MAX_ATTACHMENT_SIZE,
) -> List[AttachmentInfo]:
    """Extract attachment metadata from a parsed MIME message.

    Parts with content-disposition ``attachment``, or any part with a
    filename, are treated as attachments. Inline parts with a filename
    (e.g. an inline image) are marked ``is_inline=True``.

    Parameters
    ----------
    parsed_email:
        The parsed MIME message.
    max_attachment_size:
        Attachments larger than this are flagged ``oversized=True``;
        their payload is not retained beyond what the parser already
        decoded (the parser holds payload in memory only during this
        call).

    Returns
    -------
    list[AttachmentInfo]
        Metadata only. No attachment binaries are stored.
    """
    attachments: List[AttachmentInfo] = []
    position = 0

    for part in parsed_email.parts:
        disposition = (part.content_disposition or "inline").lower()
        filename = part.filename
        has_filename = bool(filename)

        # Treat as an attachment if disposition is attachment or there is a filename.
        if disposition != "attachment" and not has_filename:
            continue

        position += 1
        safe_name = _sanitize_filename(filename)
        category = _category_for_filename(safe_name)
        is_supported = _is_supported_category(category)
        size_bytes = part.size
        oversized = size_bytes is not None and size_bytes > max_attachment_size

        if oversized:
            logger.warning(
                "Attachment %r exceeds size limit (%s > %s)",
                safe_name,
                size_bytes,
                max_attachment_size,
            )

        attachments.append(
            AttachmentInfo(
                filename=safe_name,
                content_type=part.mime_type or None,
                disposition=disposition,
                size_bytes=size_bytes,
                content_id=part.content_id,
                is_inline=(disposition == "inline"),
                position=position,
                content_type_category=category,
                is_supported_type=is_supported,
                oversized=oversized,
            )
        )

    return attachments


def is_attachment_safe_to_store(info: AttachmentInfo) -> bool:
    """Heuristic: whether an attachment appears safe for future disk storage.

    Checks: not oversized, filename has no path separators, extension is
    a known safe category. This is a heuristic only; callers should apply
    additional validation before writing to disk.
    """
    if info.oversized:
        return False
    if "/" in info.filename or "\\" in info.filename:
        return False
    if info.filename.startswith("."):
        return False
    return info.is_supported_type
