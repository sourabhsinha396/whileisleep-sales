import secrets
from urllib.parse import urlencode
from zoneinfo import available_timezones

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponseRedirect
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError
from pydantic import Field

from apps.workspaces.apis import get_workspace

from . import google, plan, services
from .models import Mailbox, Send

api = Router(tags=["sending"])
St = Send.Status
RECENT = 30


class SendOut(Schema):
    id: int
    item: int
    kind: str
    status: str
    name: str
    company: str
    email: str
    subject: str
    body: str
    send_at: str | None
    sent_at: str | None
    not_before: str | None
    bounced: bool
    by_agent: bool
    note: str


class MailboxOut(Schema):
    email: str
    personal: bool
    mode: str
    paused: bool
    problem: str
    resting: bool
    daily_limit: int
    most: int
    timezone: str
    from_hour: int
    to_hour: int
    weekends: bool
    # How many may go out today, and how many did or will.
    today: int
    today_used: int
    # Of SPF, DKIM and DMARC.
    records_missing: list[str]


class SendingOut(Schema):
    available: bool
    # Why they can't use it. '' when they can.
    blocked: str
    mailbox: MailboxOut | None
    proposed: list[SendOut]
    planned: list[SendOut]
    recent: list[SendOut]


class SettingsIn(Schema):
    daily_limit: int = Field(None, ge=1, le=40)
    timezone: str = Field(None, max_length=60)
    from_hour: int = Field(None, ge=0, le=22)
    to_hour: int = Field(None, ge=2, le=24)
    weekends: bool = None
    paused: bool = None


class ModeIn(Schema):
    mode: Mailbox.Mode
    understood: bool = False


class ScheduleIn(Schema):
    item: int
    # As they are on their screen.
    subject: str = Field("", max_length=300)
    body: str = Field(max_length=4000)
    nobody_answered: bool = False


class ScheduleAllIn(Schema):
    emails: list[ScheduleIn] = Field(min_length=1, max_length=50)


class ScheduledOut(Schema):
    planned: int
    problems: list[str]
    # When the last of them goes out.
    send_at: str | None


class ItemIn(Schema):
    item: int


def send_out(send: Send) -> dict:
    person = send.item.person
    subject, body = send.subject, send.body
    if send.status == St.PROPOSED:
        # Their agent may have improved it since it asked.
        subject, body = services.words(send.item, send.kind)
    return {
        "id": send.id,
        "item": send.item_id,
        "kind": send.kind,
        "status": send.status,
        "name": person.name,
        "company": person.company,
        "email": person.email,
        "subject": subject or send.item.subject,
        "body": body,
        "send_at": send.send_at.isoformat() if send.send_at else None,
        "sent_at": send.sent_at.isoformat() if send.sent_at else None,
        "not_before": send.not_before.isoformat() if send.not_before else None,
        "bounced": bool(send.bounced_at),
        "by_agent": send.by_agent,
        "note": send.note,
    }


def missing(mailbox: Mailbox) -> list[str]:
    if mailbox.personal:
        return []
    domain = mailbox.email.split("@")[-1]
    return cache.get_or_set(f"mail-records:{domain}", lambda: services.records_missing(domain), 60 * 60)


def mailbox_out(mailbox: Mailbox) -> dict:
    now = timezone.now()
    today = now.astimezone(plan.zone(mailbox)).date()
    fields = ("email", "personal", "mode", "paused", "problem", "daily_limit", "timezone", "from_hour", "to_hour")
    return {
        **{name: getattr(mailbox, name) for name in fields},
        "weekends": mailbox.weekends,
        "most": plan.MAX_DAILY[mailbox.personal],
        "resting": bool(mailbox.rest_until and mailbox.rest_until > now),
        "today": plan.allowance(mailbox, today) if plan.works(mailbox, today) else 0,
        "today_used": len(plan.taken(mailbox, today)),
        "records_missing": missing(mailbox),
    }


@api.get("/workspaces/{key}/sending", response=SendingOut)
def sending(request, key: str):
    workspace = get_workspace(request, key)
    mailbox = services.mailbox_of(workspace)
    active = [send_out(send) for send in services.active(workspace)]
    recent = Send.objects.filter(item__workspace=workspace).exclude(status__in=[*Send.ACTIVE, St.CANCELLED])
    # Those that we took back ourselves have a reason.
    stopped = Send.objects.filter(item__workspace=workspace, status=St.CANCELLED).exclude(note="")
    rows = (recent | stopped).select_related("item__person", "item__workspace").order_by("-id")[:RECENT]
    return {
        "available": google.available(),
        "blocked": "" if workspace.owner.paid else services.PAID_ONLY,
        "mailbox": mailbox_out(mailbox) if mailbox else None,
        "proposed": [row for row in active if row["status"] == St.PROPOSED],
        "planned": [row for row in active if row["status"] != St.PROPOSED],
        "recent": [send_out(send) for send in rows],
    }


@api.post("/workspaces/{key}/sending/connect")
def connect(request, key: str, zone: str = "UTC"):
    """Where to go on Google to give permission."""
    workspace = get_workspace(request, key)
    services.check_plan(workspace)
    if not google.available():
        raise HttpError(400, "Sending isn't available right now.")
    state = secrets.token_urlsafe(24)
    request.session["google"] = {
        "state": state, "workspace": workspace.key, "zone": zone if zone in available_timezones() else "UTC",
    }  # fmt: skip
    return {"url": google.authorize_url(state)}


@api.get("/google/callback")
def callback(request, state: str = "", code: str = "", error: str = ""):
    # Only the browser that asked may finish, and once.
    asked = request.session.pop("google", None)
    if not asked or not secrets.compare_digest(asked["state"].encode(), state.encode()):
        return HttpResponseRedirect(f"{settings.SITE_URL}/app")
    workspace = get_workspace(request, asked["workspace"])
    services.check_plan(workspace)
    result = "refused"
    if code and not error:
        try:
            email, token = google.connect(code)
            services.connect(workspace, email, token, asked["zone"])
            result = "connected"
        except google.NotConnected:
            pass
        except google.NotReached:
            result = "failed"
    query = urlencode({"tab": "autopilot", "google": result})
    return HttpResponseRedirect(f"{settings.SITE_URL}/w/{workspace.key}/outreach?{query}")


@api.delete("/workspaces/{key}/sending/mailbox", response=SendingOut)
def disconnect(request, key: str):
    services.disconnect(services.need_mailbox(get_workspace(request, key)))
    return sending(request, key)


@api.patch("/workspaces/{key}/sending/mailbox", response=SendingOut)
def change(request, key: str, data: SettingsIn):
    mailbox = services.need_mailbox(get_workspace(request, key))
    changes = data.dict(exclude_unset=True)
    for name, value in changes.items():
        setattr(mailbox, name, value)
    if "timezone" in changes and mailbox.timezone not in available_timezones():
        raise HttpError(400, "We don't know this time zone.")
    if mailbox.to_hour - mailbox.from_hour < 2:
        raise HttpError(400, "Leave at least two hours to send in.")
    mailbox.daily_limit = min(mailbox.daily_limit, plan.MAX_DAILY[mailbox.personal])
    if changes.get("paused") is False:
        mailbox.problem = ""
    mailbox.save()
    if set(changes) - {"paused"}:
        services.plan_again(mailbox)
    return sending(request, key)


@api.post("/workspaces/{key}/sending/mode", response=SendingOut)
def mode(request, key: str, data: ModeIn):
    services.set_mode(services.need_mailbox(get_workspace(request, key)), data.mode, data.understood)
    return sending(request, key)


@api.post("/workspaces/{key}/sending", response=ScheduledOut)
def schedule(request, key: str, data: ScheduleAllIn):
    """A person approves these, as they are on their screen."""
    workspace, problems, planned = get_workspace(request, key), [], 0
    last = None
    for row in data.emails:
        try:
            send = services.schedule(
                workspace, row.item, by_agent=False, nobody_answered=row.nobody_answered,
                seen=(row.subject.strip(), row.body.strip()),
            )  # fmt: skip
            planned += 1
            last = max(last or send.send_at, send.send_at)
        except HttpError as problem:
            if len(data.emails) == 1:
                raise
            person = workspace.items.filter(pk=row.item).values_list("person__company", flat=True).first()
            problems.append(f"{person or 'Someone'}: {problem}")
    return {"planned": planned, "problems": problems, "send_at": last.isoformat() if last else None}


@api.delete("/workspaces/{key}/sending/{int:send_id}")
def cancel(request, key: str, send_id: int):
    services.cancel(get_workspace(request, key), send_id)
    return {"ok": True}


@api.post("/workspaces/{key}/sending/bounced")
def bounced(request, key: str, data: ItemIn):
    services.report_bounce(get_workspace(request, key), data.item)
    return {"ok": True}
