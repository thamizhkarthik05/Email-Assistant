"""Email account management service for MailMind AI.

Orchestrates IMAPService and SMTPService for a single configured account.
Credentials are held in memory only (never written to disk) and are never
returned to API consumers or logged.

Phase 2 limitation: a single account is supported and credentials do not
survive a backend restart. Persistent, encrypted storage is deferred to a
later phase.
"""

import logging
from typing import Optional

from app.services.email.email_config import get_provider_config
from app.services.email.email_exceptions import (
    EmailConfigurationError,
    IMAPConnectionError,
    InvalidHostnameError,
    MissingCredentialsError,
)
from app.services.email.imap_service import IMAPService
from app.services.email.smtp_service import SMTPService
from app.schemas.email_account import (
    EmailAccountConfigureRequest,
    EmailAccountConfigureResponse,
    DisconnectResponse,
    EmailConnectionStatus,
)

logger = logging.getLogger("mailmind.email.account")


class EmailAccountService:
    """Manages one configured email account and its live connections.

    The configured account (including its password) lives only in RAM for
    the lifetime of the backend process. It is cleared on disconnect or
    restart.
    """

    def __init__(self) -> None:
        self._configured = False
        self._email_address: Optional[str] = None
        self._provider: Optional[str] = None
        self._username: Optional[str] = None
        self._password: Optional[str] = None
        self._imap_host: Optional[str] = None
        self._imap_port: Optional[int] = None
        self._imap_security: Optional[str] = None
        self._smtp_host: Optional[str] = None
        self._smtp_port: Optional[int] = None
        self._smtp_security: Optional[str] = None
        self._imap_service: Optional[IMAPService] = None
        self._smtp_service: Optional[SMTPService] = None
        self._last_error: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Configuration
    # ------------------------------------------------------------------ #
    def configure(self, request: EmailAccountConfigureRequest) -> EmailAccountConfigureResponse:
        """Validate and store an email account configuration.

        Does NOT connect yet. Use :meth:`test_imap` / :meth:`test_smtp`
        to verify connectivity after configuring.
        """
        # Resolve provider defaults.
        try:
            provider_cfg = get_provider_config(request.provider)
        except EmailConfigurationError as exc:
            raise EmailConfigurationError(
                exc.message,
                code=exc.code,
                details=exc.details,
            ) from exc

        provider = request.provider.strip().lower()
        email_address = request.email_address.strip().lower()
        username = (request.username or email_address).strip() or email_address

        imap_host = request.imap_host or provider_cfg.imap.host
        imap_port = request.imap_port or provider_cfg.imap.port
        imap_security = request.imap_security or provider_cfg.imap.security
        smtp_host = request.smtp_host or provider_cfg.smtp.host
        smtp_port = request.smtp_port or provider_cfg.smtp.port
        smtp_security = request.smtp_security or provider_cfg.smtp.security

        # Custom providers must supply hostnames.
        if provider == "custom":
            if not imap_host or not smtp_host:
                raise MissingCredentialsError(
                    "Custom provider requires both IMAP and SMTP hostnames.",
                    code="missing_custom_hosts",
                )
            for label, value in (("imap_host", imap_host), ("smtp_host", smtp_host)):
                if (
                    not value.strip()
                    or len(value) > 253
                    or any(ch.isspace() for ch in value)
                    or value.startswith((".", "-"))
                    or value.endswith((".", "-"))
                ):
                    raise InvalidHostnameError(
                        f"Invalid {label}: '{value}'.",
                        code="invalid_hostname",
                        details={label: value},
                    )
        if not request.password:
            raise MissingCredentialsError(
                "Password or app password is required.",
                code="missing_password",
            )

        # Store configuration (password in memory only).
        self._configured = True
        self._email_address = email_address
        self._provider = provider
        self._username = username
        self._password = request.password
        self._imap_host = imap_host
        self._imap_port = imap_port
        self._imap_security = imap_security
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port
        self._smtp_security = smtp_security
        self._imap_service = None
        self._smtp_service = None
        self._last_error = None

        logger.info(
            "Email account configured: %s (provider=%s)", email_address, provider
        )

        return EmailAccountConfigureResponse(
            provider=provider,
            email_address=email_address,
            imap_configured=bool(imap_host),
            smtp_configured=bool(smtp_host),
            message=(
                "Account configured. Use /api/email/test/imap and "
                "/api/email/test/smtp to verify connectivity."
            ),
        )

    # ------------------------------------------------------------------ #
    # Connectivity tests
    # ------------------------------------------------------------------ #
    def _require_configured(self) -> None:
        if not self._configured or not self._password:
            raise MissingCredentialsError(
                "No email account is configured.",
                code="not_configured",
            )

    def test_imap(self) -> bool:
        """Test IMAP connectivity and authentication. Returns True on success."""
        self._require_configured()
        self._last_error = None
        service = IMAPService(
            email_address=self._email_address or "",  # type: ignore[arg-type]
            password=self._password or "",  # type: ignore[arg-type]
            imap_host=self._imap_host or "",  # type: ignore[arg-type]
            imap_port=self._imap_port or 993,
            imap_security=self._imap_security or "SSL",
            username=self._username,
        )
        try:
            service.connect()
            self._imap_service = service
            self._last_error = None
            logger.info("IMAP connectivity test passed for %s", self._email_address)
            return True
        except Exception as exc:
            self._imap_service = None
            self._last_error = str(exc)
            logger.warning("IMAP connectivity test failed for %s: %s", self._email_address, exc)
            service.disconnect()
            raise

    def test_smtp(self) -> bool:
        """Test SMTP connectivity and authentication. Returns True on success.

        Sends NOOP only; no email is submitted.
        """
        self._require_configured()
        self._last_error = None
        service = SMTPService(
            email_address=self._email_address or "",  # type: ignore[arg-type]
            password=self._password or "",  # type: ignore[arg-type]
            smtp_host=self._smtp_host or "",  # type: ignore[arg-type]
            smtp_port=self._smtp_port or 465,
            smtp_security=self._smtp_security or "SSL",
            username=self._username,
        )
        try:
            service.test_connection()  # connect + authenticate + NOOP
            self._smtp_service = service
            self._last_error = None
            logger.info("SMTP connectivity test passed for %s", self._email_address)
            return True
        except Exception as exc:
            self._smtp_service = None
            self._last_error = str(exc)
            logger.warning("SMTP connectivity test failed for %s: %s", self._email_address, exc)
            service.disconnect()
            raise

    # ------------------------------------------------------------------ #
    # Status / folders / inbox / disconnect
    # ------------------------------------------------------------------ #
    def get_status(self) -> EmailConnectionStatus:
        """Return connection status without exposing credentials."""
        imap_reachable = self._imap_service is not None and self._imap_service.is_connected()
        smtp_reachable = self._smtp_service is not None and self._smtp_service.is_connected()
        return EmailConnectionStatus(
            configured=self._configured,
            email_address=self._email_address,
            provider=self._provider,
            imap_connected=imap_reachable,
            smtp_connected=smtp_reachable,
            imap_reachable=imap_reachable,
            smtp_reachable=smtp_reachable,
            last_error=self._last_error,
        )

    def get_imap_config(self) -> Optional[dict]:
        """Return IMAP connection parameters for the configured account.

        Includes the password because the sync service needs it to
        establish its own connection. Intended for internal backend use
        only; never returned through the API.
        """
        if not self._configured or not self._password:
            return None
        return {
            "email_address": self._email_address,
            "password": self._password,
            "imap_host": self._imap_host,
            "imap_port": self._imap_port,
            "imap_security": self._imap_security,
            "username": self._username,
        }

    def list_folders(self):
        """List IMAP folders using the live IMAP service."""
        self._require_configured()
        if self._imap_service is None or not self._imap_service.is_connected():
            raise IMAPConnectionError(
                "IMAP is not connected. Run /api/email/test/imap first.",
                code="not_connected",
            )
        return self._imap_service.list_folders()

    def fetch_recent(self, limit: int = 10):
        """Fetch recent inbox metadata using the live IMAP service."""
        self._require_configured()
        if self._imap_service is None or not self._imap_service.is_connected():
            raise IMAPConnectionError(
                "IMAP is not connected. Run /api/email/test/imap first.",
                code="not_connected",
            )
        return self._imap_service.fetch_recent(limit=limit)

    def get_message_metadata(self, uid: str):
        """Return metadata for a single IMAP message by UID."""
        self._require_configured()
        if self._imap_service is None or not self._imap_service.is_connected():
            raise IMAPConnectionError(
                "IMAP is not connected. Run /api/email/test/imap first.",
                code="not_connected",
            )
        return self._imap_service.get_message_metadata(uid)

    def disconnect(self) -> DisconnectResponse:
        """Close live connections and clear the configured account from memory."""
        was_configured = self._configured
        if self._imap_service is not None:
            self._imap_service.disconnect()
            self._imap_service = None
        if self._smtp_service is not None:
            self._smtp_service.disconnect()
            self._smtp_service = None
        self._configured = False
        self._email_address = None
        self._provider = None
        self._username = None
        self._password = None
        self._imap_host = self._smtp_host = None
        self._imap_port = self._smtp_port = None
        self._imap_security = self._smtp_security = None
        self._last_error = None
        logger.info("Email account disconnected; credentials cleared from memory.")
        return DisconnectResponse(
            disconnected=was_configured,
            message="Disconnected and credentials cleared from memory.",
        )


# Module-level singleton used by the FastAPI routes (single-account Phase 2).
email_account_service = EmailAccountService()
