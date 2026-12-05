"""Centralized exception hierarchy for the MailMind AI email connectivity layer.

All exceptions are designed to be rendered into safe, credential-free API
responses. Passwords and other sensitive values are redacted from
``details`` payloads and must never be logged.
"""

from typing import Optional


class EmailError(Exception):
    """Base exception for all email connectivity errors."""

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        details: Optional[dict] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__
        self.details = details or {}

    def to_dict(self) -> dict:
        """Return a safe, credential-free dictionary representation."""
        safe_details = {
            k: v
            for k, v in self.details.items()
            if k not in ("password", "credential", "secret", "token")
        }
        return {
            "error": self.code,
            "message": self.message,
            "details": safe_details,
        }


class EmailConfigurationError(EmailError):
    """Raised when email account configuration is invalid."""


class InvalidEmailError(EmailConfigurationError):
    """Raised when an email address is invalid."""


class InvalidHostnameError(EmailConfigurationError):
    """Raised when a hostname is invalid."""


class InvalidPortError(EmailConfigurationError):
    """Raised when a port value is invalid."""


class MissingCredentialsError(EmailConfigurationError):
    """Raised when required credentials are not provided."""


class EmailAuthenticationError(EmailError):
    """Raised when email authentication fails."""


class EmailConnectionError(EmailError):
    """Raised when an email server connection cannot be established."""


class IMAPConnectionError(EmailConnectionError):
    """Raised when an IMAP connection fails."""


class SMTPConnectionError(EmailConnectionError):
    """Raised when an SMTP connection fails."""


class TLSConnectionError(EmailConnectionError):
    """Raised when TLS/SSL negotiation fails."""


class DNSResolutionError(EmailConnectionError):
    """Raised when a mail server hostname cannot be resolved."""


class ConnectionTimeoutError(EmailConnectionError):
    """Raised when an email connection operation times out."""


class MailboxUnavailableError(EmailError):
    """Raised when a mailbox cannot be accessed."""


class MessageNotFoundError(EmailError):
    """Raised when a requested email message is not found."""


class ProviderResponseError(EmailError):
    """Raised when a mail provider returns an unexpected or malformed response."""


class EmailSecurityError(EmailError):
    """Raised when a security policy violation is detected."""
