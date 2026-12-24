import csv
from datetime import timedelta
from typing import Literal

from django.core.cache import cache
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError
from pydantic import EmailStr, Field

from apps.accounts import keys, usage
from apps.accounts.usage import UsageOut
from apps.reddit.services import looking
from apps.sending.models import Send
from apps.sending.services import check_free
from apps.videos.services import outliers
from apps.videos.tasks import finding
from apps.workspaces.apis import get_workspace
from apps.x.services import good_posts
from apps.x.tasks import looking as looking_on_x
from config.web import domain_of

from . import leads, linkedin, services
from .models import DoNotContact, Outcome, QueueItem
from .rules import block, footer, mask, problems, sees_address, source_note
from .services import follow_ups_due, items_of

api = Router(tags=["outreach"])
S, A = QueueItem.Status, Outcome.Action
TODAY = 10
PAGE = 200

VIEWS = {
    "waiting": [S.LEAD, S.WAITING, S.FINDING, S.NO_EMAIL],
    "sent": [S.SENT],
    "replied": [S.REPLIED],
    "discarded": [S.NOT_INTERESTED, S.SKIPPED],
}
WRITTEN = [S.SENT, S.REPLIED]
View = Literal["waiting", "follow_up", "sent", "replied", "discarded"]


class ItemOut(Schema):
    id: int
    status: str
    note: str
    reason: str
    is_sample: bool
    is_first: bool
    can_postpone: bool
    audience: str
    name: str
    role: str
    company: str
    domain: str
    about: str
    country: str
    linkedin: str
    headline: str
    bio: str
    company_size: int | None
    source_url: str
    email: str
    email_hidden: bool
    # Goes above the footer of the first email.
    source_note: str
    email_status: str
    subject: str
    body: str
    follow_up: str
    sent_at: str | None
    follow_up_due: bool
    # The day it comes back, if they don't answer.
    follow_up_on: str | None
    followed_up: list[str]
    linkedin_note: str
    linkedin_message: str
    # When they were asked to connect, and when the message went out.
    linkedin_at: str | None
    linkedin_messaged_at: str | None
    # What they answered, and the answer drafted for it.
    reply_kind: str
    reply_said: str
    answer: str
    meeting_at: str | None
    # Why the draft can't be sent as it is: a placeholder left in, too many links, too long.
    problems: list[str]


class ItemsOut(Schema):
    items: list[ItemOut]
    counts: dict[str, int]
    # None on the free plan.
    month: UsageOut | None
    # What finding one email takes, and how many more they can find.
    email_credits: int
    emails_left: int
    # Finding emails runs on their own Icypeas key, and takes no credits.
    own_key: bool = False
    finding_people: bool
    # What the last search for people came to, and why they can't start another.
    people_note: str
    people_blocked: str


class FunnelOut(Schema):
    """Everyone so far, each step a part of the one before."""

    found: int
    # Addresses we found for them, not ones they gave us.
    emails: int
    sent: int
    replied: int
    meetings: int


class DayOut(Schema):
    day: str
    sent: int
    replied: int


class TodayOut(Schema):
    funnel: FunnelOut
    # The last two weeks, oldest first.
    days: list[DayOut]
    items: list[ItemOut]
    follow_ups: int
    # Outlier videos, until there are ideas to look at instead.
    videos: int
    # Whether we're still finding a new account's videos and posts.
    finding: bool
    ideas: int
    reddit_posts: int
    x_posts: int
    # Emails their agent wants to send, waiting for a yes.
    to_approve: int
    waiting: int
    # People we found, whose address nobody has asked for yet.
    leads: int
    sent_this_week: int
    replied_this_week: int
    footer: str


class AddIn(Schema):
    website: str = Field(max_length=300)
    name: str = Field("", max_length=160)
    email: EmailStr | Literal[""] = ""


class FindPeopleIn(Schema):
    # None: whoever is most likely to say yes.
    audience: int | None = None


class DraftIn(Schema):
    subject: str = Field(max_length=300)
    body: str = Field(max_length=4000)
    follow_up: str = Field("", max_length=2000)


class AnswerIn(Schema):
    answer: str = Field("", max_length=4000)


class LinkedInIn(Schema):
    note: str = Field("", max_length=300)
    message: str = Field("", max_length=2000)


class OutcomeIn(Schema):
    action: Outcome.Action
    reason: Outcome.Reason | Literal[""] = ""
    kind: QueueItem.ReplyKind | Literal[""] = ""


class BlockIn(Schema):
    value: str = Field(min_length=3, max_length=254)


class BlockOut(Schema):
    id: int
    value: str


def out(item: QueueItem, paid: bool) -> dict:
    person, shown = item.person, sees_address(item, paid)
    outcomes = list(item.outcomes.all())
    due_at = item.follow_up_at if item.status == S.SENT else None
    emailed = item.status not in (S.WAITING, S.SKIPPED) and services.was_emailed(item)
    sent = next((o for o in reversed(outcomes) if o.action == A.SENT), None) if emailed else None
    return {
        "id": item.id,
        "status": item.status,
        "note": item.note,
        "reason": item.reason,
        "is_sample": item.is_sample,
        "is_first": item.is_first,
        "can_postpone": item.later_until is None,
        "audience": item.audience.name if item.audience else "",
        "name": person.name,
        "role": person.role,
        "company": person.company,
        "domain": person.domain,
        "about": person.about,
        "country": person.country,
        "linkedin": person.linkedin,
        "headline": person.headline,
        "bio": person.bio,
        "company_size": person.company_size,
        # The page an address was found on shows it in full.
        "source_url": person.source_url if shown else "",
        "email": person.email if shown else mask(person.email),
        "email_hidden": bool(person.email) and not shown,
        "source_note": source_note(person),
        "email_status": person.email_status,
        "subject": item.subject,
        "body": item.body,
        "follow_up": item.follow_up,
        "sent_at": sent.created_at.isoformat() if sent else None,
        "follow_up_due": bool(due_at) and due_at <= timezone.now(),
        "follow_up_on": due_at.isoformat() if due_at else None,
        "followed_up": followed_up(outcomes, item.follow_ups_sent),
        "linkedin_note": item.linkedin_note,
        "linkedin_message": item.linkedin_message,
        "linkedin_at": item.linkedin_at and item.linkedin_at.isoformat(),
        "linkedin_messaged_at": item.linkedin_messaged_at and item.linkedin_messaged_at.isoformat(),
        "reply_kind": item.reply_kind,
        "reply_said": item.reply_said,
        "answer": item.answer,
        "meeting_at": item.meeting_at and item.meeting_at.isoformat(),
        "problems": draft_problems(item),
    }


def draft_problems(item: QueueItem) -> list[str]:
    """Only for what hasn't gone out yet."""
    if item.status == S.WAITING:
        return problems(item.subject, item.body)
    return problems(item.follow_up) if item.status == S.SENT and item.follow_up else []


def followed_up(outcomes: list[Outcome], count: int) -> list[str]:
    """The follow-ups that went out, without any that were taken back."""
    texts = []
    for before, outcome in zip([None, *outcomes], outcomes, strict=False):
        if outcome.action == A.FOLLOWED_UP:
            texts.append(outcome.text)
        elif outcome.action == A.UNDO and before and before.action == A.FOLLOWED_UP:
            texts.pop()
    return texts[-count:] if count else []


def rows_of(workspace, view: View):
    # What already has a time to go out needs nothing from them, and is on the schedule instead.
    leaving = Send.objects.filter(status__in=[Send.Status.PLANNED, Send.Status.SENDING]).values("item")
    if view == "follow_up":
        return follow_ups_due(workspace).exclude(pk__in=leaving)
    match = Q(status__in=VIEWS[view])
    if view == "waiting":
        return items_of(workspace).filter(match).exclude(linkedin.ONLY_THERE).exclude(pk__in=leaving)
    if view == "sent":
        match |= linkedin.ONLY_THERE
    return items_of(workspace).filter(match).order_by("-updated_at")


def get_item(request, key: str, item_id: int) -> QueueItem:
    return get_object_or_404(items_of(get_workspace(request, key)), pk=item_id)


@api.get("/workspaces/{key}/today", response=TodayOut)
def today(request, key: str):
    workspace = get_workspace(request, key)
    now = timezone.now()
    due = rows_of(workspace, "waiting").filter(status=S.WAITING)
    due = due.filter(Q(later_until=None) | Q(later_until__lte=now))
    # Written ones first: they take a minute, the others need writing.
    again = rows_of(workspace, "follow_up")
    # Follow-ups come first: they're the most likely to be answered, and they've waited long enough.
    rows = [*again[:TODAY], *sorted(due[:PAGE], key=lambda item: not item.body)][:TODAY]
    week = Outcome.objects.filter(item__workspace=workspace, created_at__gte=now - timedelta(days=7))
    done = week.aggregate(
        sent=Count("item", filter=Q(action=A.SENT, item__status__in=[S.SENT, S.REPLIED, S.NOT_INTERESTED])
                   | Q(action=A.CONNECTED, item__linkedin_at__isnull=False)
                   | Q(action=A.MESSAGED, item__linkedin_messaged_at__isnull=False), distinct=True),
        replied=Count("item", filter=Q(action=A.REPLIED, item__status__in=[S.REPLIED, S.NOT_INTERESTED]),
                      distinct=True),
    )  # fmt: skip
    return {
        "funnel": funnel(workspace),
        "days": days(workspace, now),
        "items": [out(item, request.user.paid) for item in rows],
        "follow_ups": again.count(),
        "videos": outliers(workspace).count(),
        "finding": leads.looking(workspace) or finding(workspace) or looking(workspace) or looking_on_x(workspace),
        "reddit_posts": workspace.reddit_posts.filter(status="waiting").count(),
        "x_posts": good_posts(workspace).count(),
        "ideas": workspace.ideas.filter(status="waiting").count(),
        "to_approve": Send.objects.filter(item__workspace=workspace, status=Send.Status.PROPOSED).count(),
        "waiting": due.count(),
        "leads": rows_of(workspace, "waiting").filter(status=S.LEAD).count(),
        "sent_this_week": done["sent"],
        "replied_this_week": done["replied"],
        "footer": footer(workspace),
    }


ANSWERED = [S.REPLIED, S.NOT_INTERESTED]
CHART_DAYS = 14


def funnel(workspace) -> dict:
    written = Q(status__in=[S.SENT, *ANSWERED]) | linkedin.ONLY_THERE
    return workspace.items.aggregate(
        found=Count("id"),
        emails=Count("id", filter=~Q(person__email="") & ~Q(person__email_status="given")),
        sent=Count("id", filter=written),
        replied=Count("id", filter=Q(status__in=ANSWERED)),
        meetings=Count("id", filter=Q(meeting_at__isnull=False)),
    )


def days(workspace, now) -> list[dict]:
    """First emails that went out and answers that came, for each of the last days. Taken back ones don't count."""
    first = (now - timedelta(days=CHART_DAYS - 1)).date()
    rows = (
        Outcome.objects.filter(item__workspace=workspace, created_at__date__gte=first)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(
            sent=Count("item", filter=Q(action=A.SENT, item__status__in=[S.SENT, *ANSWERED]), distinct=True),
            replied=Count("item", filter=Q(action=A.REPLIED, item__status__in=ANSWERED), distinct=True),
        )
    )
    by_day = {row["day"]: row for row in rows}
    return [
        {
            "day": day.isoformat(),
            "sent": by_day.get(day, {}).get("sent", 0),
            "replied": by_day.get(day, {}).get("replied", 0),
        }
        for day in (first + timedelta(days=n) for n in range(CHART_DAYS))
    ]


def cell(value) -> str:
    """A spreadsheet runs what starts like a formula, and these words came from strangers."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@api.get("/workspaces/{key}/outreach/export")
def export(request, key: str):
    """Everyone in this product's list, as a file they can open in a spreadsheet."""
    workspace = get_workspace(request, key)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="people.csv"'
    # So that Excel reads names with accents.
    response.write("\ufeff")
    rows = csv.writer(response)
    rows.writerow(
        [
            "Name",
            "Role",
            "Company",
            "Website",
            "Email",
            "LinkedIn",
            "Status",
            "Their answer",
            "Meeting",
            "Sent on",
            "Why",
        ]
    )
    for item in items_of(workspace).order_by("-updated_at")[:EXPORT_ROWS]:
        row = out(item, request.user.paid)
        rows.writerow(
            cell(value)
            for value in [
                row["name"], row["role"], row["company"], row["domain"], row["email"], row["linkedin"],
                item.get_status_display(), item.get_reply_kind_display() if item.reply_kind else "",
                (row["meeting_at"] or "")[:10], (row["sent_at"] or "")[:10], row["reason"],
            ]
        )  # fmt: skip
    return response


EXPORT_ROWS = 5000


@api.get("/workspaces/{key}/outreach", response=ItemsOut)
def outreach(request, key: str, view: View = "waiting"):
    workspace = get_workspace(request, key)
    rows = rows_of(workspace, view)
    if view == "sent":
        # Those who answered stay in the same list on the page. An agent asks for each on its own.
        rows = items_of(workspace).filter(Q(status__in=WRITTEN) | linkedin.ONLY_THERE).order_by("-updated_at")
    counts = workspace.items.aggregate(**{v: Count("id", filter=Q(status__in=s)) for v, s in VIEWS.items()})
    replied = counts.pop("replied")
    counts |= {v: rows_of(workspace, v).count() for v in ("waiting", "follow_up", "sent")}
    counts["sent"] += replied
    own_key = keys.covers(request.user, keys.S.ICYPEAS)
    return {
        "items": [out(item, request.user.paid) for item in rows[:PAGE]],
        "counts": counts,
        "month": usage.shown(request.user),
        "email_credits": usage.price("email"),
        "emails_left": 999 if own_key else usage.left(request.user) // usage.price("email"),
        "own_key": own_key,
        "finding_people": leads.looking(workspace),
        "people_note": cache.get(f"people-note:{workspace.pk}") or "",
        "people_blocked": leads.why_not(workspace),
    }


@api.post("/workspaces/{key}/outreach", response=ItemOut)
def add_person(request, key: str, data: AddIn):
    item = services.add_person(get_workspace(request, key), data.website, data.email, {"name": data.name.strip()})
    return out(get_item(request, key, item.id), request.user.paid)


@api.post("/workspaces/{key}/outreach/people")
def find_people(request, key: str, data: FindPeopleIn):
    """More people like those they sell to."""
    leads.start(get_workspace(request, key), data.audience)
    return {"ok": True}


@api.post("/workspaces/{key}/outreach/{item_id}/find", response=ItemOut)
def find_email(request, key: str, item_id: int):
    services.find_email(get_item(request, key, item_id))
    return out(get_item(request, key, item_id), request.user.paid)


@api.put("/workspaces/{key}/outreach/{item_id}/draft", response=ItemOut)
def save_draft(request, key: str, item_id: int, data: DraftIn):
    item = get_item(request, key, item_id)
    check_free(item)
    if item.status == S.SENT:
        # What was sent stays as it was.
        item.follow_up = data.follow_up.strip()
        item.save(update_fields=["follow_up", "updated_at"])
        return out(item, request.user.paid)
    if item.status != S.WAITING:
        raise HttpError(400, "This one isn't waiting to be sent any more.")
    item.subject, item.body, item.follow_up = data.subject.strip(), data.body.strip(), data.follow_up.strip()
    item.save(update_fields=["subject", "body", "follow_up", "updated_at"])
    return out(item, request.user.paid)


@api.put("/workspaces/{key}/outreach/{item_id}/answer", response=ItemOut)
def save_answer(request, key: str, item_id: int, data: AnswerIn):
    item = get_item(request, key, item_id)
    if item.status != S.REPLIED:
        raise HttpError(400, "They haven't answered, so there's nothing to answer.")
    item.answer = data.answer.strip()
    item.save(update_fields=["answer", "updated_at"])
    return out(item, request.user.paid)


@api.put("/workspaces/{key}/outreach/{item_id}/linkedin", response=ItemOut)
def save_linkedin(request, key: str, item_id: int, data: LinkedInIn):
    item = get_item(request, key, item_id)
    linkedin.check_open(item)
    linkedin.save(item, data.note, data.message)
    return out(item, request.user.paid)


@api.post("/workspaces/{key}/outreach/{item_id}/linkedin/write", response=ItemOut)
def write_linkedin(request, key: str, item_id: int):
    item = get_item(request, key, item_id)
    linkedin.write(item)
    return out(item, request.user.paid)


@api.post("/workspaces/{key}/outreach/{item_id}/outcome", response=ItemOut)
def record_outcome(request, key: str, item_id: int, data: OutcomeIn):
    services.record_outcome(get_workspace(request, key), item_id, data.action, data.reason, data.kind)
    return out(get_item(request, key, item_id), request.user.paid)


@api.get("/workspaces/{key}/do-not-contact", response=list[BlockOut])
def do_not_contact(request, key: str):
    return get_workspace(request, key).do_not_contact.all()


@api.post("/workspaces/{key}/do-not-contact", response=BlockOut)
def add_block(request, key: str, data: BlockIn):
    workspace, value = get_workspace(request, key), data.value.strip().lower()
    if "@" in value:
        name, _, host = value.partition("@")
        if not name or not domain_of(host):
            raise HttpError(400, "That doesn't look like an email address.")
    elif not (value := domain_of(value)):
        raise HttpError(400, "Enter an email address, or a website for everyone there.")
    return block(workspace, value)


@api.delete("/workspaces/{key}/do-not-contact/{entry_id}")
def delete_block(request, key: str, entry_id: int):
    get_object_or_404(DoNotContact, pk=entry_id, workspace=get_workspace(request, key)).delete()
    return {"ok": True}
