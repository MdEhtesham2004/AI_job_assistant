"""Platform mail over SMTP: messages the app itself sends (password resets).

Applications and follow-ups are different: those go out through each user's own Gmail
(integrations/gmail.py). Somebody who forgot the password cannot use that connection.
"""

import asyncio
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from typing import Protocol

import structlog

from app.core.config import Settings
from app.core.errors import AppError, ExternalServiceError

logger = structlog.get_logger("app.mail")


class MailNotConfiguredError(AppError):
    status_code = 503
    code = "MAIL_NOT_CONFIGURED"
    message = "This server cannot send email yet. Please contact the administrator."


class MailRejectedError(AppError):
    """The mail server answered with a permanent refusal: trying again does not help."""

    status_code = 502
    code = "MAIL_REJECTED"


@dataclass(frozen=True)
class OutgoingMail:
    to: str
    subject: str
    text: str
    html: str


class Mailer(Protocol):
    async def send(self, mail: OutgoingMail) -> None: ...


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        if not settings.mail_configured:
            raise MailNotConfiguredError()
        self.settings = settings

    async def send(self, mail: OutgoingMail) -> None:
        await asyncio.to_thread(self._send, self._message(mail))

    def _message(self, mail: OutgoingMail) -> EmailMessage:
        sender = self.settings.mail_sender
        message = EmailMessage()
        message["From"] = formataddr((self.settings.mail_from_name, sender))
        message["To"] = mail.to
        message["Subject"] = mail.subject
        message["Date"] = formatdate()
        message["Message-ID"] = make_msgid(domain=sender.rpartition("@")[2])
        message["Auto-Submitted"] = "auto-generated"  # no out-of-office answers, please
        message.set_content(mail.text)
        message.add_alternative(mail.html, subtype="html")
        return message

    def _connect(self) -> smtplib.SMTP:
        host, port = self.settings.smtp_host, self.settings.smtp_port
        timeout = self.settings.smtp_timeout_seconds
        context = ssl.create_default_context()  # checks the server's certificate
        if self.settings.smtp_security == "ssl":
            return smtplib.SMTP_SSL(host, port, timeout=timeout, context=context)
        server = smtplib.SMTP(host, port, timeout=timeout)
        try:
            server.starttls(context=context)
        except Exception:
            server.close()
            raise
        return server

    def _send(self, message: EmailMessage) -> None:
        try:
            with self._connect() as server:
                if self.settings.smtp_username:
                    server.login(self.settings.smtp_username, self.settings.smtp_password)
                server.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            code = _reply_code(exc)
            # Type and code only: the server's text can repeat the recipient's address.
            logger.warning("mail.send_failed", error_type=type(exc).__name__, smtp_code=code)
            if code is not None and 500 <= code < 600:
                if isinstance(exc, smtplib.SMTPAuthenticationError):
                    raise MailRejectedError(
                        "The mail server refused SMTP_USERNAME / SMTP_PASSWORD."
                    ) from exc
                raise MailRejectedError(f"The mail server refused the message ({code}).") from exc
            raise ExternalServiceError("The mail server is unavailable.") from exc


def _reply_code(exc: Exception) -> int | None:
    if isinstance(exc, smtplib.SMTPResponseException):
        return exc.smtp_code
    if isinstance(exc, smtplib.SMTPRecipientsRefused):  # one recipient per message
        return next((code for code, _ in exc.recipients.values()), None)
    return None


class LogMailer:
    """Development without SMTP: the message is written to the worker's log instead."""

    async def send(self, mail: OutgoingMail) -> None:
        logger.info("mail.dev_only", to=mail.to, subject=mail.subject, text=mail.text)


def create_mailer(settings: Settings) -> Mailer:
    if settings.app_env == "development" and not settings.mail_configured:
        return LogMailer()
    return SmtpMailer(settings)
