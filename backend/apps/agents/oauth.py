"""Lets an agent (Claude, ChatGPT or any other MCP client) sign in as one of our users.

OAuth 2.1 with PKCE and public clients only. A client is known by the address of its own metadata document, or by
registering itself. The person picks the workspaces on the frontend's /connect page.
"""

import base64
import hashlib
import json
import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from config import web

from .models import Client, Connection, Token, digest

log = logging.getLogger(__name__)
SCOPE = "sales"
CODE_SECONDS = 300
ACCESS = timedelta(hours=1)
REFRESH = timedelta(days=90)
# An answer can get lost on the way, so a used refresh token works a little longer.
REFRESH_GRACE = timedelta(seconds=60)
# Desktop apps that take the answer through an address of their own.
APP_SCHEMES = {"claude", "cursor", "vscode", "vscode-insiders", "windsurf"}
LOOPBACK = {"localhost", "127.0.0.1", "::1"}


class OAuthError(Exception):
    def __init__(self, code: str, description: str):
        super().__init__(description)
        self.code, self.description = code, description


def resource() -> str:
    return f"{settings.SITE_URL}/mcp"


@require_GET
def resource_metadata(request: HttpRequest):
    return JsonResponse(
        {
            "resource": resource(),
            "authorization_servers": [settings.SITE_URL],
            "scopes_supported": [SCOPE],
            "bearer_methods_supported": ["header"],
        }
    )


@require_GET
def server_metadata(request: HttpRequest):
    return JsonResponse(
        {
            "issuer": settings.SITE_URL,
            "authorization_endpoint": f"{settings.SITE_URL}/connect",
            "token_endpoint": f"{settings.SITE_URL}/oauth/token",
            "registration_endpoint": f"{settings.SITE_URL}/oauth/register",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none"],
            "scopes_supported": [SCOPE, "offline_access"],
            "client_id_metadata_document_supported": True,
            "authorization_response_iss_parameter_supported": True,
        }
    )


def allowed_redirect(uri) -> bool:
    """Where an answer may be sent. The /connect page opens it, so javascript: and the like must never pass."""
    if not isinstance(uri, str) or len(uri) > 500:
        return False
    try:
        parts = urlsplit(uri)
        host = parts.hostname
    except ValueError:
        return False
    if parts.fragment or parts.username:
        return False
    if parts.scheme == "https":
        return bool(host)
    return parts.scheme in APP_SCHEMES or (parts.scheme == "http" and host in LOOPBACK)


def same_redirect(asked: str, known: str) -> bool:
    if asked == known:
        return True
    # A program on the person's computer listens on whatever port is free.
    a, k = urlsplit(asked), urlsplit(known)
    return (
        a.scheme == k.scheme == "http"
        and a.hostname == k.hostname
        and a.hostname in LOOPBACK
        and (a.path, a.query) == (k.path, k.query)
    )


def limited(name: str, limit: int, seconds: int) -> bool:
    cache.add(name, 0, seconds)
    return cache.incr(name) > limit


@csrf_exempt
@require_POST
def register(request: HttpRequest):
    if limited("oauth-register", 200, 3600):
        return JsonResponse({"error": "temporarily_unavailable"}, status=429)
    try:
        data = json.loads(request.body)
        uris = data["redirect_uris"]
        name = str(data.get("client_name") or "An app")[:120]
    except (ValueError, KeyError, TypeError, AttributeError):
        uris = None
    if not isinstance(uris, list) or not 0 < len(uris) <= 10 or not all(map(allowed_redirect, uris)):
        # An app we could allow shows up here first.
        log.warning("Refused to register an app that answers to %.500r", uris)
        return JsonResponse({"error": "invalid_redirect_uri"}, status=400)
    client = Client.objects.create(client_id=secrets.token_urlsafe(24), name=name, redirect_uris=uris)
    return JsonResponse(
        {
            "client_id": client.client_id,
            "client_name": client.name,
            "redirect_uris": client.redirect_uris,
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
        },
        status=201,
    )


def find_client(client_id: str) -> tuple[str, list[str]]:
    """(name, redirect addresses)"""
    if not client_id.startswith("https://"):
        client = Client.objects.filter(client_id=client_id).first()
        if client is None:
            raise OAuthError("invalid_client", "We don't know this app. Remove the connector there and add it again.")
        return client.name, client.redirect_uris
    cached = cache.get(f"oauth-client:{digest(client_id)}")
    if cached:
        return cached
    if urlsplit(client_id).path in ("", "/") or len(client_id) > 500:
        raise OAuthError("invalid_client", "This app's address isn't valid.")
    page = web.read(client_id, kinds=("json",))
    try:
        data = json.loads(page.html) if page and page.ok else {}
        uris = [uri for uri in data["redirect_uris"] if allowed_redirect(uri)]
        if data["client_id"] != client_id or not uris:
            raise ValueError
        found = str(data.get("client_name") or urlsplit(client_id).hostname)[:120], uris
    except (ValueError, KeyError, TypeError):
        raise OAuthError("invalid_client", "We couldn't check who this app is. Try again.") from None
    cache.set(f"oauth-client:{digest(client_id)}", found, 3600)
    return found


def check_request(params: dict) -> tuple[str, str]:
    """(the app's name, where to send the answer) for a sign-in request. Errors here are shown to the person, because
    until this passes the redirect address can't be trusted."""
    name, uris = find_client(params.get("client_id", ""))
    redirect = params.get("redirect_uri") or (uris[0] if len(uris) == 1 else "")
    if not any(same_redirect(redirect, uri) for uri in uris) or not allowed_redirect(redirect):
        raise OAuthError("invalid_request", "This app asked us to send the answer somewhere it didn't register.")
    if params.get("response_type") != "code":
        raise OAuthError("unsupported_response_type", "This app asked in a way we don't support.")
    if params.get("code_challenge_method") != "S256" or len(params.get("code_challenge", "")) != 43:
        raise OAuthError("invalid_request", "This app must use PKCE with S256.")
    check_resource(params.get("resource", ""))
    return name, redirect


def check_resource(asked: str) -> None:
    if asked and asked.rstrip("/") not in (resource(), settings.SITE_URL):
        raise OAuthError("invalid_target", "This app asked for access to a different server.")


def answer(redirect: str, params: dict, **values) -> str:
    """The address that takes the person, and our answer, back to the app."""
    if params.get("state"):
        values["state"] = params["state"]
    values["iss"] = settings.SITE_URL
    return f"{redirect}{'&' if '?' in redirect else '?'}{urlencode(values)}"


def make_code(user, params: dict, name: str, redirect: str, workspace_ids: list[int]) -> str:
    code = secrets.token_urlsafe(32)
    grant = {
        "user": user.id,
        "client_id": params["client_id"],
        "name": name,
        "redirect": redirect,
        "challenge": params["code_challenge"],
        "workspaces": workspace_ids,
    }
    cache.set(f"oauth-code:{digest(code)}", grant, CODE_SECONDS)
    return code


def issue(connection: Connection) -> dict:
    now = timezone.now()
    connection.tokens.filter(expires_at__lt=now).delete()
    made = {}
    for kind, lifetime in ((Token.Kind.ACCESS, ACCESS), (Token.Kind.REFRESH, REFRESH)):
        made[kind] = secrets.token_urlsafe(32)
        Token.objects.create(connection=connection, kind=kind, digest=digest(made[kind]), expires_at=now + lifetime)
    return {
        "access_token": made[Token.Kind.ACCESS],
        "token_type": "Bearer",
        "expires_in": int(ACCESS.total_seconds()),
        "refresh_token": made[Token.Kind.REFRESH],
        "scope": SCOPE,
    }


def redeem_code(data: dict) -> dict:
    name = f"oauth-code:{digest(data.get('code', ''))}"
    grant = cache.get(name)
    # delete() says whether it was there, so of two at once only one gets through.
    if not grant or not cache.delete(name):
        raise OAuthError("invalid_grant", "This code was used or has expired.")
    proof = base64.urlsafe_b64encode(hashlib.sha256(data.get("code_verifier", "").encode()).digest()).rstrip(b"=")
    if (
        not secrets.compare_digest(proof, grant["challenge"].encode())
        or data.get("client_id") != grant["client_id"]
        or data.get("redirect_uri", grant["redirect"]) != grant["redirect"]
    ):
        raise OAuthError("invalid_grant", "This code belongs to another request.")
    connection = Connection.objects.create(
        user_id=grant["user"], client_id=grant["client_id"], name=grant["name"]
    )  # fmt: skip
    # Only those they still own.
    connection.workspaces.set(connection.user.workspaces.filter(id__in=grant["workspaces"]))
    return issue(connection)


def redeem_refresh(data: dict) -> dict:
    token = (
        Token.objects.select_for_update()
        .select_related("connection")
        .filter(kind=Token.Kind.REFRESH, digest=digest(data.get("refresh_token", "")))
        .first()
    )
    now = timezone.now()
    if token is None or token.expires_at < now or token.connection.client_id != data.get("client_id"):
        raise OAuthError("invalid_grant", "Connect again.")
    if token.used_at and now - token.used_at > REFRESH_GRACE:
        # Somebody has a copy, and we can't tell who. Both have to sign in again.
        token.connection.delete()
        raise OAuthError("invalid_grant", "Connect again.")
    if not token.used_at:
        token.used_at = now
        token.save(update_fields=["used_at"])
    return issue(token.connection)


GRANTS = {"authorization_code": redeem_code, "refresh_token": redeem_refresh}


@csrf_exempt
@require_POST
def token(request: HttpRequest):
    data = request.POST.dict()
    error = None
    # The error is kept until after the transaction: a copied token's connection must stay deleted.
    with transaction.atomic():
        try:
            redeem = GRANTS.get(data.get("grant_type", ""))
            if redeem is None:
                raise OAuthError("unsupported_grant_type", "Use authorization_code or refresh_token.")
            check_resource(data.get("resource", ""))
            body = redeem(data)
        except OAuthError as problem:
            error = problem
    if error:
        body = {"error": error.code, "error_description": error.description}
    response = JsonResponse(body, status=400 if error else 200)
    response["Cache-Control"] = "no-store"
    return response


def connection_for(request: HttpRequest) -> Connection | None:
    """Whose agent is calling."""
    kind, _, value = request.headers.get("Authorization", "").partition(" ")
    if kind.lower() != "bearer" or not value:
        return None
    found = (
        Token.objects.select_related("connection__user")
        .filter(kind=Token.Kind.ACCESS, digest=digest(value.strip()), expires_at__gt=timezone.now())
        .first()
    )
    return found.connection if found and found.connection.user.is_active else None
