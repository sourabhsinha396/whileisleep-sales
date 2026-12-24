"""What people, and their agents, can do with sending. An agent proposes; without autopilot, a person approves."""

import re
from datetime import timedelta

import httpx
from django.db import IntegrityError, transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.outreach import finder
from apps.outreach.models import Outcome, Person, QueueItem
from apps.outreach.rules import block, footer, may_contact, problems, sees_address, source_note
from apps.workspaces.models import Workspace
from config import web

from . import google, plan
from .models import Mailbox, Send

St, K = Send.Status, Send.Kind
PAID_ONLY = "Sending from your own address is part of the paid plan. You can upgrade in Settings."
# "Nobody answered" is only true for so long.
# Long enough to get over a weekend.
CHECK_LASTS = timedelta(hours=72)
# Two bounces among this many emails, and we stop.
BOUNCES, AMONG = 2, 20


def mailbox_of(workspace: Workspace) -> Mailbox | None:
    return Mailbox.objects.filter(workspace=workspace).first()


def check_plan(workspace: Workspace) -> None:
    if not workspace.owner.paid:
        raise HttpError(400, PAID_ONLY)


def need_mailbox(workspace: Workspace) -> Mailbox:
    if mailbox := mailbox_of(workspace):
        return mailbox
    raise HttpError(400, "Connect an email account first, under Outreach, Autopilot.")


def active(workspace: Workspace):
    rows = Send.objects.filter(item__workspace=workspace, status__in=Send.ACTIVE)
    return rows.select_related("item__person", "item__workspace")


def words(item: QueueItem, kind: str) -> tuple[str, str]:
    return ("", item.follow_up) if kind == K.FOLLOW_UP else (item.subject, item.body)


def kind_of(item: QueueItem) -> str:
    """What would go out next."""
    if item.status == QueueItem.Status.WAITING:
        return K.FIRST
    if item.status == QueueItem.Status.SENT and item.follow_up_at:
        if item.follow_up_at > timezone.now():
            raise HttpError(400, f"The follow-up is due on {item.follow_up_at:%Y-%m-%d}. Ask again then.")
        return K.FOLLOW_UP
    raise HttpError(400, "There's nothing to send to this person now.")


def check_words(item: QueueItem, kind: str) -> None:
    subject, body = words(item, kind)
    if not body.strip() or (kind == K.FIRST and not subject.strip()):
        raise HttpError(400, "Write it first.")
    if found := problems(subject, body):
        raise HttpError(400, f"This email can't go out as it is. {' '.join(found)}")


def check_may_send(item: QueueItem) -> None:
    person = item.person
    if not person.email:
        raise HttpError(400, "There's no address for this person.")
    if not sees_address(item, item.workspace.owner.paid):
        raise HttpError(400, "This address is hidden on the free plan, so it can't be written to.")
    if not may_contact(item.workspace, person.email, person.domain):
        raise HttpError(400, "They asked not to be contacted, or they're on the do-not-contact list.")


def address_works(item: QueueItem) -> None:
    """Emails to addresses that don't exist are what gets an account blocked first. Raises when we can't tell."""
    person = item.person
    if person.email_status != Person.EmailStatus.GUESS:
        return
    page = web.read(person.source_url) if person.source_url else None
    if page and page.ok and person.email.lower() in finder.emails_in(page.html):
        status = Person.EmailStatus.PUBLISHED
    else:
        status = Person.EmailStatus.CHECKED
        user = item.workspace.owner
        reoon = keys.key_for(user, keys.S.REOON)
        if not reoon:
            raise HttpError(400, "We can't check this address right now, so we won't send to it. Try again later.")
        if not usage.spend(user, usage.Kind.EMAILS, usage.price("check"), keys.S.REOON):
            raise HttpError(400, f"We couldn't confirm this address. {usage.too_few(user, usage.price('check'))}")
        try:
            verdict = finder.reoon("verify", reoon, email=person.email, mode="power").get("status")
        except finder.ReoonError as error:
            raise HttpError(400, str(error)) from None
        if verdict not in ("safe", "valid"):
            raise HttpError(400, "This address may not exist, so we won't send to it.")
    person.email_status = status
    person.save(update_fields=["email_status"])


def lock(sender: str) -> None:
    """One plan at a time for each account, in whatever product, so that two never take the same place."""
    list(Mailbox.objects.select_for_update().filter(email=sender).order_by("pk").values_list("pk", flat=True))


def schedule(
    workspace: Workspace,
    item_id: int,
    *,
    by_agent: bool,
    not_before=None,
    nobody_answered=False,
    seen: tuple[str, str] | None = None,
) -> Send:
    """Gives an email its time, or asks a person to approve it."""
    check_plan(workspace)
    mailbox = need_mailbox(workspace)
    item = workspace.items.select_related("person", "workspace__owner").filter(pk=item_id).first()
    if item is None:
        raise HttpError(404, "There's nobody with that id in this product.")
    kind = kind_of(item)
    check_words(item, kind)
    check_may_send(item)
    looked_at = timezone.now() if nobody_answered else None
    if kind == K.FOLLOW_UP and not by_agent and not looked_at:
        # Their agent may have looked when it asked.
        asked = item.sends.filter(status=St.PROPOSED).first()
        if asked and asked.no_answer_at and timezone.now() - asked.no_answer_at < CHECK_LASTS:
            looked_at = asked.no_answer_at
    if kind == K.FOLLOW_UP and not looked_at:
        raise HttpError(400, "Look in their mailbox first. A follow-up only goes out if nobody answered.")
    address_works(item)
    proposed = by_agent and mailbox.mode != Mailbox.Mode.AUTO
    try:
        with transaction.atomic():
            lock(mailbox.email)
            item = (
                QueueItem.objects.select_for_update(of=("self",)).select_related("person", "workspace").get(pk=item.pk)
            )
            # Their agent may have rewritten it since the page was loaded.
            if seen is not None and seen != words(item, kind_of(item)):
                raise HttpError(409, "This changed after you opened it. Read it again before it goes out.")
            if kind_of(item) != kind:
                raise HttpError(400, "There's nothing to send to this person now.")
            check_words(item, kind)
            old = Send.objects.filter(item=item, status__in=Send.ACTIVE).first()
            if old and (by_agent or old.status != St.PROPOSED):
                raise HttpError(400, "This one is already waiting to go out.")
            send = old or Send(item=item)
            send.kind, send.sender, send.by_agent = kind, mailbox.email, by_agent
            send.subject, send.body = words(item, kind)
            send.not_before = not_before or send.not_before
            send.no_answer_at = looked_at
            if proposed:
                send.status, send.send_at = St.PROPOSED, None
            else:
                now = timezone.now()
                earliest = max(send.not_before or now, now + plan.HOLD if by_agent else now)
                send.status, send.send_at = St.PLANNED, plan.choose(mailbox, send, earliest)
            send.save()
            return send
    except IntegrityError:
        raise HttpError(400, "This one is already waiting to go out.") from None
    except ValueError as error:
        raise HttpError(400, str(error)) from None


def cancel(workspace: Workspace, send_id: int) -> None:
    with transaction.atomic():
        send = Send.objects.select_for_update().filter(pk=send_id, item__workspace=workspace).first()
        if send is None or send.status not in (St.PROPOSED, St.PLANNED):
            raise HttpError(400, "It's too late to stop this one.")
        send.status = St.CANCELLED
        send.save(update_fields=["status"])


def plan_again(mailbox: Mailbox) -> None:
    """After their hours or limit changed. Keeps the order."""
    now = timezone.now()
    with transaction.atomic():
        lock(mailbox.email)
        rows = Send.objects.filter(item__workspace=mailbox.workspace, sender=mailbox.email, status=St.PLANNED)
        planned = list(rows.select_related("item__person").order_by("send_at", "id"))
        rows.update(send_at=None)
        for send in planned:
            earliest = max(send.not_before or now, send.created_at + plan.HOLD if send.by_agent else now)
            send.send_at = plan.choose(mailbox, send, earliest)
            send.save(update_fields=["send_at"])


def set_mode(mailbox: Mailbox, mode: str, understood: bool) -> None:
    """Only the app calls this, for a person. No agent tool may."""
    if mode == Mailbox.Mode.AUTO:
        check_plan(mailbox.workspace)
        if not understood:
            raise HttpError(400, "Read the warning and tick the box first.")
        mailbox.understood_at = timezone.now()
    mailbox.mode = mode
    with transaction.atomic():
        lock(mailbox.email)
        mailbox.save(update_fields=["mode", "understood_at"])
        if mode == Mailbox.Mode.ASK:
            # What nobody approved waits for them again.
            Send.objects.filter(item__workspace=mailbox.workspace, status=St.PLANNED, by_agent=True).update(
                status=St.PROPOSED, send_at=None
            )


def connect(workspace: Workspace, email: str, refresh_token: str, timezone_name: str) -> Mailbox:
    personal = email.split("@")[-1] in plan.SHARED_HOSTS
    old = mailbox_of(workspace)
    if old and old.email == email:
        # The same account again: their settings stay.
        old.refresh_token, old.problem, old.paused, old.rest_until = refresh_token, "", False, None
        old.save()
        return old
    if old:
        disconnect(old)
    return Mailbox.objects.create(
        workspace=workspace, email=email, refresh_token=refresh_token, personal=personal, timezone=timezone_name,
        daily_limit=5 if personal else 10,
    )  # fmt: skip


def disconnect(mailbox: Mailbox) -> None:
    Send.objects.filter(item__workspace=mailbox.workspace, status__in=[St.PROPOSED, St.PLANNED]).update(
        status=St.CANCELLED, note="The email account was disconnected."
    )
    others = Mailbox.objects.filter(email=mailbox.email).exclude(pk=mailbox.pk).exists()
    mailbox.delete()
    # Google takes back every permission for this account at once, so not while another product uses it.
    if not others:
        google.forget(mailbox.refresh_token)


def check_free(item: QueueItem) -> None:
    """The words stay as approved until it went out or was taken back."""
    if item.sends.filter(status__in=[St.PLANNED, St.SENDING]).exists():
        raise HttpError(400, "This email has a time to go out. Take it off the schedule to change it.")


def quote(first: Send) -> str:
    lines = "\n".join(f"> {line}".rstrip() for line in first.body.strip().splitlines())
    return f"On {first.sent_at:%d %B %Y}, I wrote:\n{lines}"


def message_of(send: Send, mailbox: Mailbox) -> tuple[bytes, str]:
    """The whole email, and the conversation it belongs to."""
    workspace = send.item.workspace
    first = None
    if send.kind == K.FOLLOW_UP:
        first = send.item.sends.filter(kind=K.FIRST, status=St.SENT, sender=mailbox.email).order_by("-sent_at").first()
    subject = send.subject if send.kind == K.FIRST else re.sub(r"^(re:\s*)?", "Re: ", send.item.subject, flags=re.I)
    note = source_note(send.item.person) if send.kind == K.FIRST else ""
    parts = [send.body.strip(), "\n".join(filter(None, [note, footer(workspace)])), quote(first) if first else ""]
    raw = google.message(
        (workspace.sender_name or workspace.name, mailbox.email), send.item.person.email, subject,
        "\n\n".join(part for part in parts if part), send.message_id, first.message_id if first else "",
    )  # fmt: skip
    return raw, first.thread_id if first else ""


def report_bounce(workspace: Workspace, item_id: int) -> None:
    """They, or their agent, saw it come back."""
    with transaction.atomic():
        send = (
            Send.objects.select_for_update(of=("self",))
            .filter(item__workspace=workspace, item_id=item_id, status=St.SENT)
            .select_related("item__person").order_by("-sent_at").first()
        )  # fmt: skip
        if send is None:
            raise HttpError(400, "We didn't send anything to this person.")
        if send.bounced_at:
            return
        send.bounced_at = timezone.now()
        send.save(update_fields=["bounced_at"])
        QueueItem.objects.filter(pk=item_id).update(follow_up_at=None, note="The email came back.")
        block(workspace, send.item.person.email)
        latest = Send.objects.filter(sender=send.sender, status=St.SENT).order_by("-sent_at")[:AMONG]
        if sum(bool(s.bounced_at) for s in latest) >= BOUNCES:
            Mailbox.objects.filter(email=send.sender).update(
                paused=True,
                problem="Several emails came back, which can get your account blocked. Check the addresses first.",
            )


def records_missing(domain: str) -> list[str]:
    """What proves that email from this domain is really theirs. Public, so we can look."""

    def has(name: str, start: str) -> bool:
        with web.client(timeout=10) as http:
            data = http.get("https://dns.google/resolve", params={"name": name, "type": "TXT"}).json()
        return any(start in row.get("data", "").replace('"', "").lower() for row in data.get("Answer") or [])

    try:
        return [
            label
            for label, name, start in (
                ("SPF", domain, "v=spf1"),
                # The name Google gives it, unless they chose another.
                ("DKIM", f"google._domainkey.{domain}", "p="),
                ("DMARC", f"_dmarc.{domain}", "v=dmarc1"),
            )
            if not has(name, start)
        ]
    except (httpx.HTTPError, ValueError):
        return []


def outcome_of(send: Send) -> str:
    return Outcome.Action.SENT if send.kind == K.FIRST else Outcome.Action.FOLLOWED_UP
