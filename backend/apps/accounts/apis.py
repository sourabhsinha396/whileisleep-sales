import httpx
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError
from pydantic import EmailStr, Field

from apps.workspaces.services import create_workspace
from config import mail, web

from . import keys
from .links import user_to_confirm, user_to_reset
from .models import ApiKey, User
from .tasks import send_confirmation, send_reset

api = Router(tags=["accounts"])
LOGIN_TRIES = 10
LOGIN_WINDOW = 15 * 60
MAILS_PER_HOUR = 3


class SignupIn(Schema):
    email: EmailStr
    password: str = Field(max_length=128)
    website: str = Field("", max_length=300)


class LoginIn(Schema):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class WorkspaceRow(Schema):
    key: str
    name: str
    website: str


class MeOut(Schema):
    email: str
    name: str
    paid: bool
    confirm_email: bool
    workspaces: list[WorkspaceRow]

    @staticmethod
    def resolve_confirm_email(user):
        return settings.CONFIRM_EMAILS and user.email_confirmed_at is None and mail.available()

    @staticmethod
    def resolve_workspaces(user):
        return user.workspaces.all()


class ForgotIn(Schema):
    email: EmailStr


class TokenIn(Schema):
    token: str = Field(max_length=500)


class ResetIn(TokenIn):
    password: str = Field(max_length=128)


def check_password(password: str) -> None:
    try:
        validate_password(password)
    except ValidationError as error:
        raise HttpError(400, " ".join(error.messages)) from None


def may_mail(kind: str, email: str) -> bool:
    """A few an hour, so nobody can fill someone's inbox from here."""
    sent = f"mail:{kind}:{email}"
    cache.add(sent, 0, 60 * 60)
    return cache.incr(sent) <= MAILS_PER_HOUR


@api.post("/signup", response=MeOut, auth=None)
def signup(request, data: SignupIn):
    check_password(data.password)
    try:
        with transaction.atomic():
            user = User.objects.create_user(data.email, data.password)
            create_workspace(user, data.website)
    except IntegrityError:
        raise HttpError(400, "There is already an account with this email. Log in instead.") from None
    if settings.CONFIRM_EMAILS:
        send_confirmation.delay_on_commit(user.id)
    login(request, user)
    return user


@api.post("/login", response=MeOut, auth=None)
def log_in(request, data: LoginIn):
    email = data.email.strip().lower()
    tries = f"login:{email}"
    cache.add(tries, 0, LOGIN_WINDOW)
    if cache.incr(tries) > LOGIN_TRIES:
        raise HttpError(429, "Too many tries. Wait 15 minutes and try again.")
    user = authenticate(request, username=email, password=data.password)
    if user is None:
        raise HttpError(400, "That email and password don't match.")
    cache.delete(tries)
    login(request, user)
    return user


@api.post("/logout", auth=None)
def log_out(request):
    logout(request)
    return {"ok": True}


@api.post("/confirm-email", auth=None)
def confirm_email(request, data: TokenIn):
    user = user_to_confirm(data.token)
    if user is None:
        raise HttpError(400, "This link is too old or incomplete. Log in to get a new one.")
    User.objects.filter(pk=user.pk, email_confirmed_at=None).update(email_confirmed_at=timezone.now())
    return {"ok": True}


@api.post("/confirm-email/send")
def confirm_email_again(request):
    if not may_mail("confirm", request.user.email):
        raise HttpError(429, "We've sent a few already. Check your spam folder, or try again in an hour.")
    send_confirmation.delay_on_commit(request.user.id)
    return {"ok": True}


@api.post("/forgot-password", auth=None)
def forgot_password(request, data: ForgotIn):
    """Says the same whether or not there is an account."""
    if not mail.available():
        raise HttpError(503, "We can't send emails right now. Please write to us instead.")
    email = data.email.strip().lower()
    if may_mail("reset", email):
        send_reset.delay_on_commit(email)
    return {"ok": True}


@api.post("/reset-password", response=MeOut, auth=None)
def reset_password(request, data: ResetIn):
    check_password(data.password)
    with transaction.atomic():
        user = user_to_reset(data.token)
        if user is None:
            raise HttpError(400, "This link was already used or is too old. Ask for a new one.")
        user.set_password(data.password)
        user.email_confirmed_at = user.email_confirmed_at or timezone.now()
        user.save(update_fields=["password", "email_confirmed_at"])
        # The new password ends every other login. Whoever got in may have let an agent in too.
        user.connections.all().delete()
    cache.delete(f"login:{user.email}")
    login(request, user)
    return user


@api.get("/me", response=MeOut)
def me(request):
    return request.user


class LimitIn(Schema):
    daily_limit: int = Field(ge=1, le=100_000)


class KeyIn(Schema):
    value: str = Field(min_length=8, max_length=300)
    daily_limit: int | None = Field(None, ge=1, le=100_000)


class KeyOut(Schema):
    service: str
    # The last 4 characters, and '' when they have none. The key itself never leaves the server.
    ending: str
    # Requests a day with it. Without a key, what we would start with.
    daily_limit: int
    used_today: int


# Calls that cost nothing, or next to it, and that only a working key gets through.
CHECKS = {
    ApiKey.Service.YOUTUBE: ("https://www.googleapis.com/youtube/v3/i18nRegions?part=id", "X-Goog-Api-Key", ""),
    ApiKey.Service.APIFY: ("https://api.apify.com/v2/users/me", "Authorization", "Bearer "),
    ApiKey.Service.X: ("https://api.x.com/2/usage/tweets", "Authorization", "Bearer "),
    ApiKey.Service.OPENROUTER: ("https://openrouter.ai/api/v1/key", "Authorization", "Bearer "),
}
HINTS = {
    ApiKey.Service.YOUTUBE: " Check that the YouTube Data API is turned on for it.",
    ApiKey.Service.X: " It needs the Bearer Token of your app.",
}


def check_key(service: str, value: str) -> None:
    """Asks the service itself, so that nobody finds out later that their key has a typo."""
    from apps.outreach import finder, icypeas

    name = ApiKey.Service(service).label
    if service == ApiKey.Service.REOON:
        try:
            finder.reoon("check-account-balance", value)
        except finder.ReoonError:
            raise HttpError(400, "Reoon didn't accept this key.") from None
        return
    if service == ApiKey.Service.ICYPEAS:
        try:
            icypeas.count({"currentJobTitle": {"include": ["Founder"]}}, value)
        except icypeas.IcypeasError:
            raise HttpError(400, "Icypeas didn't accept this key.") from None
        return
    url, header, prefix = CHECKS[service]
    try:
        with web.client(timeout=15) as http:
            response = http.get(url, headers={header: prefix + value})
    except httpx.HTTPError:
        raise HttpError(400, f"{name} didn't answer. Try again in a minute.") from None
    # X answers 403 for a token that works but may not read its own usage.
    refused = response.status_code == 401 if service == ApiKey.Service.X else response.status_code != 200
    if refused:
        raise HttpError(400, f"{name} didn't accept this key.{HINTS.get(service, '')}")


def keys_of(user: User) -> list[dict]:
    have = {key.service: key for key in user.api_keys.all()}
    return [
        {
            "service": service,
            "ending": key.ending if key else "",
            "daily_limit": keys.limit_of(key) if key else keys.REQUESTS_PER_DAY[service],
            "used_today": keys.used_today(key) if key else 0,
        }
        for service, key in ((service, have.get(service)) for service in ApiKey.Service.values)
    ]


@api.get("/keys", response=list[KeyOut])
def list_keys(request):
    return keys_of(request.user)


@api.put("/keys/{service}", response=list[KeyOut])
def save_key(request, service: ApiKey.Service, data: KeyIn):
    value = data.value.strip()
    if any(letter.isspace() for letter in value):
        raise HttpError(400, "A key has no spaces. Paste only the key.")
    check_key(service, value)
    saved = {"value": value, "ending": value[-4:]}
    if data.daily_limit:
        saved["daily_limit"] = data.daily_limit
    ApiKey.objects.update_or_create(user=request.user, service=service, defaults=saved)
    keys.forget(request.user)
    return keys_of(request.user)


@api.patch("/keys/{service}", response=list[KeyOut])
def change_limit(request, service: ApiKey.Service, data: LimitIn):
    key = get_object_or_404(request.user.api_keys, service=service)
    key.daily_limit = data.daily_limit
    key.save(update_fields=["daily_limit", "updated_at"])
    keys.forget(request.user)
    return keys_of(request.user)


@api.delete("/keys/{service}", response=list[KeyOut])
def delete_key(request, service: ApiKey.Service):
    request.user.api_keys.filter(service=service).delete()
    keys.forget(request.user)
    return keys_of(request.user)
