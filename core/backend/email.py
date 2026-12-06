"""Send email with SMTP settings from .env.

If SMTP_HOST is not set (normal in development), the email is logged to the console
instead, so invite and reset links still work without an email account.
"""

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from core.backend.config import settings

log = logging.getLogger("retailyst.email")


@dataclass
class SentEmail:
    to: str
    subject: str
    body: str


# Emails that were only logged (no SMTP). Tests read this list.
console_outbox: list[SentEmail] = []


def send_email(to: str, subject: str, body: str) -> None:
    if not settings.smtp_host:
        console_outbox.append(SentEmail(to, subject, body))
        log.warning("SMTP is not set. Email to %s\nSubject: %s\n\n%s", to, subject, body)
        print(f"\n--- Email to {to}: {subject} ---\n{body}\n---\n", flush=True)
        return

    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    try:
        if settings.smtp_port == 465:
            server: smtplib.SMTP = smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=20)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
            server.starttls()
        with server:
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password or "")
            server.send_message(message)
    except (smtplib.SMTPException, OSError):
        # Emails are sent in the background; never crash the request because of email.
        log.exception("Could not send email to %s", to)
