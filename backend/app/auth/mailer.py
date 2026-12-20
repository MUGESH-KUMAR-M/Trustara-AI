"""
Pluggable mailer (M2-05): `console` logs messages (and keeps them in an
in-memory outbox that tests and the dev mail catcher read); `smtp` sends them.
"""

from __future__ import annotations

import asyncio
import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class Message:
    to: str
    subject: str
    body: str


@dataclass
class ConsoleMailer:
    outbox: list[Message] = field(default_factory=list)

    async def send(self, to: str, subject: str, body: str) -> None:
        self.outbox.append(Message(to, subject, body))
        del self.outbox[:-200]                      # bounded
        logger.info("email_console", to=to, subject=subject, body=body)


class SmtpMailer:
    async def send(self, to: str, subject: str, body: str) -> None:
        s = get_settings()
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = s.MAIL_FROM, to, subject
        msg.set_content(body)

        def _send() -> None:
            with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=20) as smtp:
                smtp.starttls()
                if s.SMTP_USERNAME:
                    smtp.login(s.SMTP_USERNAME, s.SMTP_PASSWORD)
                smtp.send_message(msg)

        await asyncio.to_thread(_send)
        logger.info("email_sent", to=to, subject=subject)


_console = ConsoleMailer()


def get_mailer() -> ConsoleMailer | SmtpMailer:
    return SmtpMailer() if get_settings().MAIL_BACKEND == "smtp" else _console


def console_outbox() -> list[Message]:
    return _console.outbox
