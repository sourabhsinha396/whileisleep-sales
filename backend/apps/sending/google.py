"""Google: permission to send from someone's account, and sending."""

import base64
import logging
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import urlencode

import httpx
from django.conf import settings

from config import web

log = logging.getLogger(__name__)
SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
WHO = "https://openidconnect.googleapis.com/v1/userinfo"
SEND = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


class NotConnected(Exception):
    """They, or their company, took our permission away."""


class SlowDown(Exception):
    """Google's own limit for this account."""


class Refused(Exception):
    """Google won't send this email. Nothing went out."""


class NotReached(Exception):
    """Nothing went out, and a later try may work."""


class Unsure(Exception):
    """It may have gone out."""


def available() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def callback_url() -> str:
    return f"{settings.SITE_URL}/api/google/callback"


def authorize_url(state: str) -> str:
    fields = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": callback_url(),
        "response_type": "code",
        "scope": f"openid email {SEND_SCOPE}",
        "state": state,
        # Only this combination always returns a token that lasts.
        "access_type": "offline",
        "prompt": "consent select_account",
    }
    return f"{AUTHORIZE}?{urlencode(fields)}"


def token(**fields) -> dict:
    secret = {"client_id": settings.GOOGLE_CLIENT_ID, "client_secret": settings.GOOGLE_CLIENT_SECRET}
    try:
        with web.client(timeout=20) as http:
            response = http.post(TOKEN, data={**secret, **fields})
        data = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise NotReached from error
    if response.status_code >= 500 or response.status_code == 429:
        raise NotReached
    if response.status_code >= 400 or "access_token" not in data:
        if data.get("error") != "invalid_grant":
            log.error("Google refused a token request: %s", data.get("error"))
            raise NotReached
        raise NotConnected
    return data


def connect(code: str) -> tuple[str, str]:
    """The address they chose, and the token that lets us send from it."""
    data = token(grant_type="authorization_code", code=code, redirect_uri=callback_url())
    # They can untick a permission on Google's page.
    if SEND_SCOPE not in data.get("scope", "").split() or not data.get("refresh_token"):
        raise NotConnected
    try:
        with web.client(timeout=20) as http:
            who = http.get(WHO, headers={"Authorization": f"Bearer {data['access_token']}"}).json()
    except (httpx.HTTPError, ValueError) as error:
        raise NotReached from error
    if not who.get("email") or not who.get("email_verified"):
        raise NotConnected
    return who["email"].lower(), data["refresh_token"]


def forget(refresh_token: str) -> None:
    try:
        with web.client(timeout=10) as http:
            http.post(REVOKE, data={"token": refresh_token})
    except httpx.HTTPError:
        log.warning("Google didn't answer when a mailbox was disconnected.")


def message(sender: tuple[str, str], to: str, subject: str, body: str, message_id: str, answers: str = "") -> bytes:
    email = EmailMessage()
    # A line break in a header would start another one.
    email["From"] = formataddr((" ".join(sender[0].split()), sender[1]))
    email["To"] = to
    email["Subject"] = " ".join(subject.split())
    email["Message-ID"] = message_id
    if answers:
        email["In-Reply-To"] = email["References"] = answers
    email.set_content(body)
    return email.as_bytes()


def send(refresh_token: str, raw: bytes, thread_id: str = "") -> str:
    """Returns the id of the conversation in their mailbox."""
    access = token(grant_type="refresh_token", refresh_token=refresh_token)["access_token"]
    data = {"raw": base64.urlsafe_b64encode(raw).decode()} | ({"threadId": thread_id} if thread_id else {})
    try:
        with web.client(timeout=60) as http:
            response = http.post(SEND, headers={"Authorization": f"Bearer {access}"}, json=data)
    except httpx.ConnectError as error:
        raise NotReached from error
    except httpx.HTTPError as error:
        raise Unsure from error
    if response.status_code >= 500:
        raise Unsure
    if response.status_code == 401:
        raise NotConnected
    if response.status_code >= 400:
        problem = response.text[:2000].lower()
        if response.status_code == 429 or "limit" in problem or "quota" in problem:
            raise SlowDown
        if "insufficient" in problem or "delegation denied" in problem:
            raise NotConnected
        log.error("Google refused an email: %s", response.status_code)
        raise Refused
    try:
        return response.json().get("threadId", "")
    except ValueError:
        return ""
