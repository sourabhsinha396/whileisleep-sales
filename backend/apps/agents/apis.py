from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError

from apps.workspaces.apis import MAX_INSTRUCTIONS, get_workspace, keywords_of
from apps.workspaces.models import Audience, Fact, Workspace

from . import oauth
from .models import Suggestion
from .tools import full

api = Router(tags=["agents"])


class RequestIn(Schema):
    """What the app put in the address of the /connect page."""

    client_id: str = ""
    redirect_uri: str = ""
    response_type: str = ""
    code_challenge: str = ""
    code_challenge_method: str = ""
    resource: str = ""
    state: str = ""


class AllowIn(RequestIn):
    workspaces: list[str]


class AppOut(Schema):
    name: str
    # Where the answer goes. The name is whatever the app says, but this can't be made up.
    goes_to: str


class UrlOut(Schema):
    url: str


class ConnectionOut(Schema):
    id: int
    name: str
    workspaces: list[str]
    last_used_at: str | None


class SuggestionOut(Schema):
    id: int
    kind: str
    fields: dict
    why: str


def checked(data: RequestIn) -> tuple[str, str]:
    try:
        return oauth.check_request(data.dict())
    except oauth.OAuthError as error:
        raise HttpError(400, error.description) from None


@api.post("/connect/check", response=AppOut, auth=None)
def check(request, data: RequestIn):
    # Checking an app may read a page of its site, so a stranger can't have us do it without end.
    if oauth.limited("connect-check", 300, 600):
        raise HttpError(429, "Too many people are connecting right now. Try again in a few minutes.")
    name, redirect = checked(data)
    parts = oauth.urlsplit(redirect)
    where = "this computer" if parts.hostname in oauth.LOOPBACK else parts.hostname
    return {"name": name, "goes_to": where if parts.scheme.startswith("http") else f"the {parts.scheme} app"}


@api.post("/connect/allow", response=UrlOut)
def allow(request, data: AllowIn):
    name, redirect = checked(data)
    ids = list(request.user.workspaces.filter(key__in=data.workspaces).values_list("id", flat=True))
    if not ids:
        raise HttpError(400, "Pick at least one product.")
    params = data.dict()
    return {"url": oauth.answer(redirect, params, code=oauth.make_code(request.user, params, name, redirect, ids))}


@api.post("/connect/deny", response=UrlOut)
def deny(request, data: RequestIn):
    _, redirect = checked(data)
    return {"url": oauth.answer(redirect, data.dict(), error="access_denied")}


@api.get("/connections", response=list[ConnectionOut])
def connections(request):
    return [
        {
            "id": c.id,
            "name": c.name,
            "workspaces": [w.name for w in c.workspaces.all()],
            "last_used_at": c.last_used_at.isoformat() if c.last_used_at else None,
        }
        for c in request.user.connections.prefetch_related("workspaces")
    ]


@api.delete("/connections/{connection_id}")
def disconnect(request, connection_id: int):
    get_object_or_404(request.user.connections, pk=connection_id).delete()
    return {"ok": True}


@api.get("/workspaces/{key}/suggestions", response=list[SuggestionOut])
def suggestions(request, key: str):
    return get_workspace(request, key).suggestions.all()


def add_instruction(workspace: Workspace, text: str) -> None:
    """On a line of its own, under what they wrote themselves."""
    now = Workspace.objects.select_for_update().get(pk=workspace.pk)
    together = f"{now.agent_instructions}\n{text}".strip()
    if len(together) > MAX_INSTRUCTIONS:
        raise HttpError(400, "Your instructions are full. Make them shorter first.")
    now.agent_instructions = together
    now.save(update_fields=["agent_instructions"])


@api.post("/workspaces/{key}/suggestions/{suggestion_id}/accept")
def accept(request, key: str, suggestion_id: int):
    workspace = get_workspace(request, key)
    with transaction.atomic():
        suggestion = get_object_or_404(workspace.suggestions.select_for_update(), pk=suggestion_id)
        if full(workspace, suggestion.kind):
            raise HttpError(400, "Your product page is full. Remove one there first.")
        if suggestion.kind == Suggestion.Kind.AUDIENCE:
            audience = Audience(workspace=workspace, **suggestion.fields)
            audience.keywords = keywords_of(audience)
            audience.save()
        elif suggestion.kind == Suggestion.Kind.INSTRUCTION:
            add_instruction(workspace, suggestion.fields["text"])
        else:
            Fact.objects.create(workspace=workspace, origin=Fact.Origin.AGENT, **suggestion.fields)
        suggestion.delete()
    return {"ok": True}


@api.delete("/workspaces/{key}/suggestions/{suggestion_id}")
def dismiss(request, key: str, suggestion_id: int):
    get_object_or_404(get_workspace(request, key).suggestions, pk=suggestion_id).delete()
    return {"ok": True}
