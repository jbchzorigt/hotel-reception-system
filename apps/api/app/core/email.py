"""Outbound email.

Two backends, selected by `EMAIL_BACKEND`:
- "console" (default): logs the message and appends it to the in-memory `outbox`
  so dev flows and tests can inspect what would have been sent.
- "smtp": real delivery via the SMTP_* settings.

Emails here carry credentials and reset codes — never log them in production
(the console backend is a dev/test tool; production must configure SMTP).
"""
from __future__ import annotations

import smtplib
from dataclasses import dataclass
from email.mime.text import MIMEText

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("app.email")


@dataclass
class Email:
    to: str
    subject: str
    body: str


# Console-backend sink (dev/tests). Newest last.
outbox: list[Email] = []


def _send_console(message: Email) -> None:
    outbox.append(message)
    logger.info(
        "EMAIL (console backend)\n  To: %s\n  Subject: %s\n%s",
        message.to,
        message.subject,
        "\n".join(f"  | {line}" for line in message.body.splitlines()),
    )


def _send_smtp(message: Email) -> None:
    mime = MIMEText(message.body, "plain", "utf-8")
    mime["Subject"] = message.subject
    mime["From"] = settings.EMAIL_FROM
    mime["To"] = message.to
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
        if settings.SMTP_TLS:
            server.starttls()
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.sendmail(settings.EMAIL_FROM, [message.to], mime.as_string())


def send_email(to: str, subject: str, body: str) -> None:
    message = Email(to=to, subject=subject, body=body)
    if settings.EMAIL_BACKEND == "smtp":
        _send_smtp(message)
    else:
        _send_console(message)
