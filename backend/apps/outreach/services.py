"""What people, and their agents, can do with the queue. Both go through here, so both keep the same rules."""

from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.workspaces.models import Workspace
from config.web import domain_of

from . import finder, linkedin
from .models import Outcome, Person, QueueItem
from .rules import block, may_contact, sees_address
from .tasks import find_address

S, A = QueueItem.Status, Outcome.Action

# What each action may follow, and where it leads.
MOVES = {
    A.SENT: ({S.WAITING}, S.SENT),
    A.SKIP: ({S.LEAD, S.WAITING, S.NO_EMAIL}, S.SKIPPED),
    # A first email or a follow-up, which stay what they are.
    A.LATER: ({S.WAITING, S.SENT}, None),
    A.FOLLOWED_UP: ({S.SENT}, S.SENT),
    A.STOP: ({S.SENT}, S.SENT),
    # LinkedIn goes on beside the emails, so these leave the status alone.
    A.CONNECTED: ({*linkedin.WAITING, S.SENT}, None),
    A.MESSAGED: ({*linkedin.WAITING, S.SENT}, None),
    A.REPLIED: ({S.SENT}, S.REPLIED),
    A.MEETING: ({S.SENT, S.REPLIED}, S.REPLIED),
    A.NOT_INTERESTED: ({S.SENT, S.REPLIED}, S.NOT_INTERESTED),
}


# How long to wait for an answer before each follow-up. After the last one we leave them alone.
FOLLOW_UP_AFTER = [timedelta(days=4), timedelta(days=7)]
LATER = timedelta(hours=18)


def items_of(workspace: Workspace):
    return workspace.items.select_related("person", "audience").prefetch_related("outcomes")


def follow_ups_due(workspace: Workspace):
    """Sent, no answer yet, and time to write again. The one waiting longest comes first."""
    return items_of(workspace).filter(status=S.SENT, follow_up_at__lte=timezone.now()).order_by("follow_up_at", "id")


def pays_with_credits(user, person: Person | None = None) -> bool:
    """Someone we found, or anyone on the paid plan. With their own Icypeas key, `usage.spend` takes nothing."""
    return bool(person and person.from_icypeas) or keys.full(user, keys.S.ICYPEAS)


def spend_a_find(user, person: Person | None = None) -> None:
    """Takes the credits before we look. `find_address` gives them back when there's no address of theirs."""
    day = f"finds:{user.id}:{timezone.now():%Y-%m-%d}"
    cache.add(day, 0, 60 * 60 * 25)
    most = settings.FINDS_PER_DAY
    if cache.incr(day) > most:
        raise HttpError(429, f"You can look up {most} companies a day. Come back tomorrow.")
    amount = usage.price("email")
    if pays_with_credits(user, person) and not usage.spend(user, usage.Kind.EMAILS, amount):
        raise HttpError(429, f"{usage.too_few(user, amount)} You can still add people whose email you have.")


def find_email(item: QueueItem) -> None:
    """For someone we found, or once more after upgrading or when their site was down."""
    with transaction.atomic():
        # Two clicks at once must not both pay.
        now = QueueItem.objects.select_for_update().get(pk=item.pk)
        if now.status not in (S.LEAD, S.NO_EMAIL):
            raise HttpError(400, "There's nothing to look for here.")
        spend_a_find(item.workspace.owner, item.person)
        QueueItem.objects.filter(pk=item.pk).update(status=S.FINDING, note="")
        transaction.on_commit(lambda: find_address.delay(item.pk))


def add_person(
    workspace: Workspace, website: str, email: str = "", person: dict | None = None, item: dict | None = None
) -> QueueItem:
    """Someone to write to. Without an address, we look for one on the website."""
    domain, email = domain_of(website), email.lower()
    if not domain:
        raise HttpError(400, "That doesn't look like a website. Try something like theirsite.com.")
    if not may_contact(workspace, email, domain):
        raise HttpError(400, "They asked not to be contacted, or they're on your do-not-contact list.")
    if not email:
        if workspace.items.filter(person__domain=domain).exists():
            raise HttpError(400, "You already have this one in your list.")
        spend_a_find(workspace.owner)
    details = {"company": domain, "email_status": Person.EmailStatus.GIVEN if email else ""} | (person or {})
    try:
        with transaction.atomic():
            person = Person.objects.create(workspace=workspace, domain=domain, email=email, **details)
            item = QueueItem.objects.create(
                workspace=workspace, person=person, status=S.WAITING if email else S.FINDING, score=95, **(item or {})
            )
            if not email:
                transaction.on_commit(lambda: find_address.delay(item.id))
    except IntegrityError:
        raise HttpError(400, "You already have this one in your list.") from None
    return item


ABOUT_THEM = ("role", "linkedin", "headline", "bio")


def is_someone_else(before: str, now: str) -> bool:
    """Not when a surname was added or a typo in one of the names was fixed."""
    return not set(finder.unidecoded(before).split()) & set(finder.unidecoded(now).split())


@transaction.atomic
def correct_person(item: QueueItem, changes: dict, draft: dict, ours: dict | None = None) -> QueueItem:
    """What an agent found out later about someone nobody has written to. `changes` has only what is new, and `ours` is
    what we know of them when we showed them to the agent."""
    item = QueueItem.objects.select_for_update(of=("self",)).select_related("person", "workspace").get(pk=item.pk)
    person, E = item.person, Person.EmailStatus
    if item.status == S.FINDING:
        raise HttpError(400, "We're still looking for their address. Try again in a minute.")
    if item.status not in (S.LEAD, S.NO_EMAIL, S.WAITING) or linkedin.was_reached(item):
        raise HttpError(400, "They were written to or skipped already, so this one stays as it is.")
    if person.workspace_id is None:
        raise HttpError(400, "This one is a sample, so it can't be changed.")
    changes = {name: value for name, value in changes.items() if value and value != getattr(person, name)}
    renamed = "name" in changes
    if (renamed or draft) and item.body and (item.subject, item.body) != (item.written_subject, item.written_body):
        raise HttpError(400, "The person changed this draft themselves, so it stays as it is.")
    if renamed and item.body and not draft:
        raise HttpError(400, "The draft was written to somebody else. Send a new subject and body with the name.")
    other = renamed and is_someone_else(person.name, changes["name"])
    if person.email_status == E.GIVEN and (other or "email" in changes):
        raise HttpError(400, "The person gave this address themselves, so it stays as it is.")
    if "email" in changes:
        if person.email_status == E.CHECKED and not other and finder.is_personal(person.email):
            raise HttpError(400, "We checked that their address exists, so it stays as it is.")
        if not may_contact(item.workspace, changes["email"], person.domain):
            raise HttpError(400, "They asked not to be contacted, or they're on the do-not-contact list.")
        # Nobody has checked it yet, whatever the agent says.
        changes["email_status"] = E.GUESS
    if other:
        # What we knew was about somebody else, and so were the notes for LinkedIn.
        changes = dict.fromkeys(ABOUT_THEM, "") | (ours or {}) | changes | {"from_icypeas": ours is not None}
        item.linkedin_note = item.linkedin_message = ""
        item.written_linkedin = []
        if (
            "email" not in changes
            and finder.is_personal(person.email)
            and not finder.is_theirs(person.email, changes["name"])
        ):
            changes |= {"email": "", "email_status": "", "source_url": ""}
    for name, value in changes.items():
        setattr(person, name, value)
    for name, value in draft.items():
        setattr(item, name, value)
    if "email" in changes:
        item.status, item.note = S.WAITING if person.email else S.NO_EMAIL, ""
    try:
        with transaction.atomic():
            person.save()
    except IntegrityError:
        raise HttpError(400, "They already have this person in their list.") from None
    item.save()
    return item


def record_outcome(
    workspace: Workspace, item_id: int, action: str, reason: str = "", kind: str = "", said: str = ""
) -> None:
    """`kind` and `said` go with replied: what sort of answer it was, and what it said."""
    with transaction.atomic():
        item = get_object_or_404(QueueItem.objects.select_for_update().filter(workspace=workspace), pk=item_id)
        last = item.outcomes.last()
        if action == A.UNDO:
            undo(workspace, item, last)
        else:
            details = act(workspace, item, action)
            if action == A.REPLIED:
                item.reply_kind, item.reply_said = kind, said.strip()[:400]
            item.save(update_fields=CHANGED)
            Outcome.objects.create(item=item, action=action, reason=reason if action == A.SKIP else "", **details)
            return
        Outcome.objects.create(item=item, action=action)


CHANGED = [
    "status", "later_until", "follow_up", "written_follow_up", "follow_up_at", "follow_ups_sent", "linkedin_at",
    "linkedin_messaged_at", "reply_kind", "reply_said", "meeting_at", "updated_at",
]  # fmt: skip


REACHED_AT = {A.CONNECTED: "linkedin_at", A.MESSAGED: "linkedin_messaged_at"}


def unwritten(item: QueueItem) -> str:
    """Where someone waits before an email went out."""
    person = item.person
    never_looked = person.from_icypeas and not person.checked_at
    return S.WAITING if person.email else S.LEAD if never_looked else S.NO_EMAIL


def was_emailed(item: QueueItem) -> bool:
    """Whether a first email went out, and wasn't taken back."""
    outcomes, sent = list(item.outcomes.all()), False
    for before, outcome in zip([None, *outcomes], outcomes, strict=False):
        if outcome.action == A.SENT:
            sent = True
        elif outcome.action == A.UNDO and before and before.action == A.SENT:
            sent = False
    return sent


def next_follow_up(sent: int):
    return timezone.now() + FOLLOW_UP_AFTER[sent] if sent < len(FOLLOW_UP_AFTER) else None


def act(workspace: Workspace, item: QueueItem, action: str) -> dict:
    """Changes the item. Returns what undoing it will need."""
    allowed, status = MOVES[action]
    first = item.status == S.WAITING
    if action in (A.REPLIED, A.MEETING, A.NOT_INTERESTED) and linkedin.was_reached(item):
        allowed = allowed | {S.LEAD, S.NO_EMAIL, S.WAITING}
    if (
        item.status not in allowed
        or (action == A.LATER and first and item.later_until)
        or (action in (A.LATER, A.FOLLOWED_UP, A.STOP) and not first and not item.follow_up_at)
        or (action == A.CONNECTED and linkedin.was_reached(item))
        or (action == A.MESSAGED and item.linkedin_messaged_at)
    ):
        raise HttpError(400, "That can't be done with this one now. Reload the page.")
    if action == A.SENT and not sees_address(item, workspace.owner.paid):
        raise HttpError(400, "You can't see this address yet, so it can't have been sent.")
    details = {"due_before": item.follow_up_at}
    if action == A.SENT:
        item.follow_up_at = next_follow_up(0)
    elif action == A.FOLLOWED_UP:
        details["text"] = item.follow_up
        item.follow_ups_sent += 1
        item.follow_up = item.written_follow_up = ""
        item.follow_up_at = next_follow_up(item.follow_ups_sent)
    elif action == A.STOP:
        item.follow_up_at = None
    elif action == A.MEETING:
        if item.meeting_at:
            raise HttpError(400, "A meeting is already recorded for this person.")
        details["text"] = item.status
        item.meeting_at, item.follow_up_at = timezone.now(), None
    elif action in (A.CONNECTED, A.MESSAGED):
        linkedin.check_open(item)
        setattr(item, REACHED_AT[action], timezone.now())
    elif action == A.LATER and first:
        item.later_until = timezone.now() + LATER
    elif action == A.LATER:
        item.follow_up_at = timezone.now() + LATER
    elif action == A.NOT_INTERESTED:
        item.follow_up_at = None
        # Without an address the status alone keeps them out: the rest of the company didn't say no.
        if item.person.email:
            block(workspace, item.person.email)
    item.status = status or item.status
    return details


def still_open(item: QueueItem) -> str:
    """Before they answered. Some were only written to on LinkedIn."""
    return unwritten(item) if linkedin.was_reached(item) and not was_emailed(item) else S.SENT


def undo(workspace, item: QueueItem, last: Outcome | None) -> None:
    """Takes back the last thing they did, once."""
    if last is None or last.action == A.UNDO:
        raise HttpError(400, "There's nothing to undo.")
    if last.action == A.LATER and item.status == S.WAITING:
        item.later_until = None
    elif last.action in (A.LATER, A.STOP):
        item.follow_up_at = last.due_before
    elif last.action == A.FOLLOWED_UP:
        item.follow_up, item.follow_up_at = last.text, last.due_before
        item.follow_ups_sent -= 1
    elif last.action == A.SKIP:
        item.status = unwritten(item)
    elif last.action == A.SENT:
        item.status, item.follow_up_at = S.WAITING, None
    elif last.action in REACHED_AT:
        setattr(item, REACHED_AT[last.action], None)
    elif last.action == A.REPLIED:
        item.status, item.reply_kind, item.reply_said = still_open(item), "", ""
    elif last.action == A.MEETING:
        item.meeting_at, item.follow_up_at = None, last.due_before
        item.status = S.REPLIED if last.text == S.REPLIED else still_open(item)
    elif last.action == A.NOT_INTERESTED:
        before = item.outcomes.exclude(pk=last.pk).last()
        item.status = S.REPLIED if before and before.action == A.REPLIED else still_open(item)
        item.follow_up_at = last.due_before
        workspace.do_not_contact.filter(value=item.person.email.lower()).delete()
    item.save(update_fields=CHANGED)
