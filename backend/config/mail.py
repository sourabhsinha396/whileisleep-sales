"""Emails about accounts, sent through Brevo. Only background jobs call `send`: Brevo may be slow or down."""

import logging
from dataclasses import dataclass
from html import escape

import httpx
from django.conf import settings

from . import web

log = logging.getLogger(__name__)
SEND_URL = "https://api.brevo.com/v3/smtp/email"


class NotSent(Exception):
    """Worth another try later."""


@dataclass
class Mail:
    to: str
    subject: str
    lines: list[str]
    # What the button says, and where it goes.
    button: tuple[str, str]
    note: str

    def text(self) -> str:
        return "\n\n".join([*self.lines, "{}:\n{}".format(*self.button), self.note])

    def html(self) -> str:
        label, url = (escape(part) for part in self.button)
        lines = "".join(f'<p style="margin:0 0 16px">{escape(line)}</p>' for line in self.lines)
        return (
            '<div style="max-width:520px;margin:0 auto;padding:24px;font-family:Arial,sans-serif;font-size:15px;'
            'line-height:1.6;color:#101828"><p style="margin:0 0 24px;font-size:18px;font-weight:700">'
            f"{escape(settings.MAIL_FROM_NAME)}</p>{lines}"
            f'<p style="margin:24px 0"><a href="{url}" style="display:inline-block;padding:12px 22px;'
            'border-radius:999px;background:#3a66b5;color:#ffffff;font-weight:600;text-decoration:none">'
            f'{label}</a></p><p style="margin:0 0 16px;font-size:13px;color:#667085;word-break:break-all">{url}</p>'
            f'<p style="margin:0;font-size:13px;color:#667085">{escape(self.note)}</p></div>'
        )


def available() -> bool:
    # On your own computer, an email without a Brevo key is written to the worker's log.
    return settings.MAIL_ENABLED or settings.DEBUG


def send(mail: Mail) -> None:
    """Raises NotSent when trying again may help. Anything else is for whoever runs the server."""
    if not settings.MAIL_ENABLED:
        if settings.DEBUG:
            log.warning("Email to %s: %s\n\n%s", mail.to, mail.subject, mail.text())
        return
    try:
        with web.client(timeout=15) as http:
            response = http.post(
                SEND_URL,
                headers={"api-key": settings.BREVO_API_KEY},
                json={
                    "sender": {"email": settings.MAIL_FROM, "name": settings.MAIL_FROM_NAME},
                    "to": [{"email": mail.to}],
                    "subject": mail.subject,
                    "textContent": mail.text(),
                    "htmlContent": mail.html(),
                },
            )
    except httpx.HTTPError as error:
        raise NotSent(type(error).__name__) from None
    if response.status_code == 429 or response.status_code >= 500:
        raise NotSent(f"Brevo answered {response.status_code}.")
    if response.status_code >= 400:
        # Such as a wrong key, or a sender that Brevo hasn't verified.
        log.error("Brevo refused an email (%s): %s", response.status_code, response.text[:200])
