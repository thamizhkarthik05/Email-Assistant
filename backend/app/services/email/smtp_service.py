"""SMTP connection service for MailMind AI.

Built on the Python standard library ``smtplib``. Provides connection,
authentication, and a safe connectivity test. No email is ever sent during
a connectivity test.
"""

import logging
import socket
import ssl
import smtplib
from typing import Optional

from app.services.email.email_exceptions import (
    ConnectionTimeoutError,
    DNSResolutionError,
    EmailAuthenticationError,
    SMTPConnectionError,
    TLSConnectionError,
)

logger = logging.getLogger("mailmind.email.smtp")


class SMTPService:
    """Reusable SMTP connection and authentication service.

    A successful ``test_connection()`` only verifies that the server can be
    reached and that the credentials authenticate. It does NOT send an
    email. Message submission belongs to a later phase and requires explicit
    user authorization.
    """

    def __init__(
        self,
        *,
        email_address: str,
        password: str,
        smtp_host: str,
        smtp_port: int,
        smtp_security: str = "SSL",
        timeout: int = 30,
        username: Optional[str] = None,
    ) -> None:
        self.email_address = email_address
        self._password = password  # in-memory only; never logged
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_security = smtp_security.upper()
        self.timeout = timeout
        self.username = username or email_address
        self._smtp: Optional[smtplib.SMTP] = None
        self._connected = False
        self._authenticated = False

    # ------------------------------------------------------------------ #
    # Connection / authentication
    # ------------------------------------------------------------------ #
    def connect(self) -> None:
        """Establish a secure SMTP connection (SSL or STARTTLS).

        Raises:
            DNSResolutionError: hostname cannot be resolved.
            TLSConnectionError: SSL/TLS negotiation failed.
            ConnectionTimeoutError: connection timed out.
            SMTPConnectionError: any other SMTP transport failure.
        """
        self.disconnect()
        try:
            if self.smtp_security == "SSL":
                self._smtp = smtplib.SMTP_SSL(
                    self.smtp_host,
                    self.smtp_port,
                    timeout=self.timeout,
                )
            else:
                self._smtp = smtplib.SMTP(
                    self.smtp_host,
                    self.smtp_port,
                    timeout=self.timeout,
                )
                if self.smtp_security == "STARTTLS":
                    self._smtp.starttls(context=ssl.create_default_context())
            self._connected = True
            logger.info("SMTP connected to %s:%s", self.smtp_host, self.smtp_port)
        except socket.gaierror as exc:
            logger.warning("SMTP DNS resolution failed for %s: %s", self.smtp_host, exc)
            self._connected = False
            raise DNSResolutionError(
                f"Cannot resolve SMTP host '{self.smtp_host}'",
                code="dns_resolution_failed",
                details={"host": self.smtp_host},
            ) from exc
        except (ssl.SSLError, smtplib.SMTPNotSupportedError) as exc:
            logger.warning("SMTP TLS failure for %s: %s", self.smtp_host, exc)
            self._connected = False
            raise TLSConnectionError(
                f"TLS/SSL negotiation failed with '{self.smtp_host}'",
                code="tls_failed",
                details={"host": self.smtp_host, "port": self.smtp_port},
            ) from exc
        except socket.timeout as exc:
            logger.warning("SMTP connection timed out for %s", self.smtp_host)
            self._connected = False
            raise ConnectionTimeoutError(
                f"SMTP connection to '{self.smtp_host}' timed out",
                code="connection_timeout",
                details={"host": self.smtp_host, "port": self.smtp_port},
            ) from exc
        except smtplib.SMTPException as exc:
            logger.warning("SMTP connection error for %s: %s", self.smtp_host, exc)
            self._connected = False
            raise SMTPConnectionError(
                f"SMTP connection to '{self.smtp_host}' failed",
                code="smtp_connection_failed",
                details={"host": self.smtp_host, "port": self.smtp_port},
            ) from exc

    def authenticate(self) -> None:
        """Authenticate with the SMTP server.

        Raises EmailAuthenticationError if credentials are rejected.
        Requires an active connection.
        """
        if not self.is_connected():
            raise SMTPConnectionError(
                "SMTP session is not open",
                code="not_connected",
            )
        try:
            self._smtp.login(self.username, self._password)  # type: ignore[union-attr]
            self._authenticated = True
            logger.info("SMTP authenticated for %s", self.email_address)
        except smtplib.SMTPAuthenticationError as exc:
            logger.warning("SMTP authentication failed for %s", self.email_address)
            self._authenticated = False
            raise EmailAuthenticationError(
                "SMTP authentication failed. Verify your username and password/app password.",
                code="authentication_failed",
                details={"email": self.email_address},
            ) from exc
        except smtplib.SMTPException as exc:
            logger.warning("SMTP authentication error for %s: %s", self.email_address, exc)
            self._authenticated = False
            raise SMTPConnectionError(
                "SMTP authentication failed",
                code="authentication_error",
            ) from exc

    def test_connection(self) -> None:
        """Safe connectivity test: connect, authenticate, NOOP.

        Sends NOOP only. No email is submitted or delivered.
        """
        self.connect()
        try:
            self.authenticate()
            # NOOP verifies the session is alive without sending mail.
            self._smtp.noop()  # type: ignore[union-attr]
            logger.info("SMTP connectivity test passed for %s", self.email_address)
        except Exception:
            self.disconnect()
            raise

    def is_connected(self) -> bool:
        return self._connected and self._smtp is not None

    def is_authenticated(self) -> bool:
        return self._authenticated

    def disconnect(self) -> None:
        """Safely close the SMTP connection if one is open."""
        if self._smtp is not None:
            try:
                self._smtp.quit()
            except Exception as exc:  # cleanup must not raise
                logger.debug("SMTP quit raised (ignored during cleanup): %s", exc)
            finally:
                self._smtp = None
        self._connected = False
        self._authenticated = False
