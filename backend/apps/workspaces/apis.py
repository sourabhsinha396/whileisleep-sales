from datetime import timedelta
from typing import Annotated, Literal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import ModelSchema, Router, Schema
from ninja.errors import HttpError
from pydantic import Field, model_validator

from .models import Audience, Fact, MailApp, ReplyLength, Workspace
from .reading import words
from .services import create_workspace
from .steps import steps, tick

api = Router(tags=["workspaces"])
MAX_AUDIENCES = 8
MAX_FACTS = 40
MAX_INSTRUCTIONS = 2000
# A reading that takes longer than this was lost with its worker.
READING_LIMIT = timedelta(minutes=3)


def get_workspace(request, key: str) -> Workspace:
    return get_object_or_404(Workspace.objects.select_related("owner"), key=key, owner=request.user)


class NewWorkspace(Schema):
    website: str = Field("", max_length=300)
    name: str = Field("", max_length=120)


class AudienceOut(ModelSchema):
    class Meta:
        model = Audience
        fields = [
            "id", "name", "problem", "offer", "role", "not_fit", "countries", "size_min", "size_max", "for_work",
        ]  # fmt: skip


class AudienceIn(Schema):
    name: str = Field(min_length=1, max_length=160)
    problem: str = Field("", max_length=500)
    offer: str = Field("", max_length=500)
    role: str = Field("", max_length=160, description="Whoever can say yes to paying for it")
    not_fit: str = Field("", max_length=500)
    countries: list[Annotated[str, Field(pattern="^[A-Z]{2}$")]] = Field(
        [], max_length=80, description="Two-letter codes, such as GB. Empty: anywhere"
    )
    size_min: int | None = Field(None, ge=1, le=1_000_000, description="People at the company")
    size_max: int | None = Field(None, ge=1, le=1_000_000)
    for_work: bool = Field(True, description="They buy it for their company or own business, not for private use")

    @model_validator(mode="after")
    def sizes_in_order(self):
        if self.size_min and self.size_max and self.size_min > self.size_max:
            raise ValueError("The smallest company size can't be above the largest.")
        return self


class FactOut(ModelSchema):
    class Meta:
        model = Fact
        fields = ["id", "kind", "text", "origin"]


class FactIn(Schema):
    kind: Fact.Kind
    text: str = Field(min_length=1, max_length=500)


class WorkspaceOut(ModelSchema):
    audiences: list[AudienceOut]
    facts: list[FactOut]

    class Meta:
        model = Workspace
        fields = [
            "key", "name", "website", "reading", "about", "where", "competitors", "audiences_confirmed",
            "sender_name", "sender_email", "mail_app", "postal_address", "tone", "never_say", "reply_length",
            "reply_instructions", "agent_instructions", "hidden_pages",
        ]  # fmt: skip


class WorkspaceIn(Schema):
    """Only the fields sent are changed."""

    name: str = Field(None, min_length=1, max_length=120)
    about: str = Field(None, max_length=2000)
    where: str = Field(None, max_length=300)
    competitors: str = Field(None, max_length=300)
    audiences_confirmed: bool = None
    sender_name: str = Field(None, max_length=120)
    sender_email: str = Field(None, max_length=254, pattern=r"^([^@\s]+@[^@\s]+\.[^@\s]+)?$")
    mail_app: MailApp = None
    postal_address: str = Field(None, max_length=300)
    tone: str = Field(None, max_length=300)
    never_say: str = Field(None, max_length=500)
    reply_length: ReplyLength = None
    reply_instructions: str = Field(None, max_length=1000)
    agent_instructions: str = Field(None, max_length=MAX_INSTRUCTIONS)
    hidden_pages: list[Literal["youtube", "reddit", "x"]] = Field(None, max_length=3)


class StepOut(Schema):
    key: str
    optional: bool
    # We saw it ourselves, so nobody can untick it.
    seen: bool
    done: bool


class StepIn(Schema):
    done: bool


class DescribeIn(Schema):
    sells: str = Field(min_length=3, max_length=1000)
    buyers: str = Field(min_length=3, max_length=160)
    where: str = Field("", max_length=300)


@api.post("/workspaces", response=WorkspaceOut)
@transaction.atomic
def create(request, data: NewWorkspace):
    return create_workspace(request.user, data.website, data.name)


@api.get("/workspaces/{key}", response=WorkspaceOut)
def read(request, key: str):
    workspace = get_workspace(request, key)
    if workspace.reading == Workspace.Reading.READING and timezone.now() - workspace.reading_since > READING_LIMIT:
        workspace.reading = Workspace.Reading.ASK
        workspace.save(update_fields=["reading"])
    return workspace


@api.patch("/workspaces/{key}", response=WorkspaceOut)
def update(request, key: str, data: WorkspaceIn):
    workspace = get_workspace(request, key)
    changes = data.dict(exclude_unset=True)
    for name, value in changes.items():
        setattr(workspace, name, value.strip() if isinstance(value, str) else value)
    if "hidden_pages" in changes:
        workspace.hidden_pages = sorted(set(workspace.hidden_pages))
    workspace.save(update_fields=list(changes))
    return workspace


@api.get("/workspaces/{key}/steps", response=list[StepOut])
def read_steps(request, key: str):
    return steps(get_workspace(request, key))


@api.put("/workspaces/{key}/steps/{step}", response=list[StepOut])
def tick_step(request, key: str, step: str, data: StepIn):
    workspace = get_workspace(request, key)
    tick(workspace, step, data.done)
    return steps(get_workspace(request, key))


@api.post("/workspaces/{key}/describe", response=WorkspaceOut)
def describe(request, key: str, data: DescribeIn):
    """What they tell us when there was no website to read."""
    from apps.outreach.tasks import find_first_people

    workspace = get_workspace(request, key)
    if workspace.reading != Workspace.Reading.ASK:
        raise HttpError(400, "This workspace is already set up.")
    with transaction.atomic():
        workspace.about, workspace.where = data.sells.strip(), data.where.strip()
        workspace.keywords = words(f"{data.buyers} {data.sells}")
        workspace.reading, workspace.reading_since = Workspace.Reading.READING, timezone.now()
        workspace.save()
        Audience.objects.create(workspace=workspace, name=data.buyers.strip(), keywords=workspace.keywords)
        transaction.on_commit(lambda: find_first_people.delay(workspace.id))
    workspace.refresh_from_db()
    return workspace


def keywords_of(data: AudienceIn) -> list[str]:
    return words(f"{data.name} {data.role} {data.problem}")


@api.post("/workspaces/{key}/audiences", response=AudienceOut)
def add_audience(request, key: str, data: AudienceIn):
    workspace = get_workspace(request, key)
    if workspace.audiences.count() >= MAX_AUDIENCES:
        raise HttpError(400, f"Keep it to {MAX_AUDIENCES} audiences. Remove one first.")
    return Audience.objects.create(workspace=workspace, keywords=keywords_of(data), **data.dict())


@api.put("/workspaces/{key}/audiences/{audience_id}", response=AudienceOut)
def update_audience(request, key: str, audience_id: int, data: AudienceIn):
    workspace = get_workspace(request, key)
    audience = get_object_or_404(workspace.audiences, pk=audience_id)
    for name, value in data.dict().items():
        setattr(audience, name, value.strip() if isinstance(value, str) else value)
    # The words found on their websites still hold; what they typed adds to them.
    audience.keywords = list(dict.fromkeys([*keywords_of(data), *audience.keywords]))[:16]
    audience.save()
    return audience


@api.delete("/workspaces/{key}/audiences/{audience_id}")
def delete_audience(request, key: str, audience_id: int):
    workspace = get_workspace(request, key)
    get_object_or_404(workspace.audiences, pk=audience_id).delete()
    return {"ok": True}


@api.post("/workspaces/{key}/facts", response=FactOut)
def add_fact(request, key: str, data: FactIn):
    workspace = get_workspace(request, key)
    if workspace.facts.count() >= MAX_FACTS:
        raise HttpError(400, f"Keep it to {MAX_FACTS} facts. Remove one first.")
    return Fact.objects.create(workspace=workspace, **data.dict())


@api.put("/workspaces/{key}/facts/{fact_id}", response=FactOut)
def update_fact(request, key: str, fact_id: int, data: FactIn):
    fact = get_object_or_404(get_workspace(request, key).facts, pk=fact_id)
    fact.kind, fact.text, fact.origin = data.kind, data.text.strip(), Fact.Origin.PERSON
    fact.save()
    return fact


@api.delete("/workspaces/{key}/facts/{fact_id}")
def delete_fact(request, key: str, fact_id: int):
    get_object_or_404(get_workspace(request, key).facts, pk=fact_id).delete()
    return {"ok": True}
