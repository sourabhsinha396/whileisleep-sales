"""Notes for LinkedIn. We never open it, sign in or send: the person copies this and sends it by hand."""

import re

from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import usage
from apps.workspaces.models import Workspace
from apps.workspaces.reading import clean
from config import ai

from .models import QueueItem
from .rules import may_contact

S = QueueItem.Status
# What a free LinkedIn account may put in a request to connect. Premium allows 300.
NOTE = 200
MESSAGE = 700
WRITTEN_A_DAY = 30
PROFILE = r"^(https://([a-z]+\.)?linkedin\.com/in/\S+)?$"
WAITING = [S.LEAD, S.NO_EMAIL, S.WAITING, S.FINDING]

REACHED = Q(linkedin_at__isnull=False) | Q(linkedin_messaged_at__isnull=False)
# Without an address LinkedIn was the way to reach them, so there's nothing left to write.
ONLY_THERE = REACHED & Q(status__in=[S.LEAD, S.NO_EMAIL])

WRITE = """You help the maker of a small product get to know one person on LinkedIn, who could be a customer.

Return JSON: {"note": "", "message": ""}

"note" goes with the request to connect. At most 22 words after the greeting: LinkedIn cuts off longer ones. First
their work or company, then openly that the maker builds something for people in that job, in general words. Don't name
the product, don't pitch, and ask nothing.
"message" is sent once they accept. At most 50 words, in short sentences. One problem that people in their job have, the
one thing the product does about it, and one easy question at the end.

Both:
- Start with "Hi" and their first name. Write in the language of their headline and bio.
- Plain words, the way one person writes to another. No praise, nothing "caught your eye".
- Never say that you read or saw their profile, and don't repeat their headline.
- Never make up facts, customers or experience, about them or the maker. Only state numbers found in the material.
- No links, emoji, hashtags, em dashes, exclamation marks or buzzwords. No sign-off: their name is on LinkedIn."""


def was_reached(item: QueueItem) -> bool:
    return bool(item.linkedin_at or item.linkedin_messaged_at)


def check_open(item: QueueItem) -> None:
    if not item.person.linkedin:
        raise HttpError(400, "We don't know their LinkedIn page.")
    if item.status not in [*WAITING, S.SENT] or not may_contact(item.workspace, item.person.email, item.person.domain):
        raise HttpError(400, "This one isn't open any more.")


def save(item: QueueItem, note: str, message: str, ours: bool = False) -> None:
    """`ours` when we or their agent wrote it, so that we can tell what the person changed."""
    # What was sent stays as it was.
    if not item.linkedin_at:
        item.linkedin_note = note.strip()
    if not item.linkedin_messaged_at:
        item.linkedin_message = message.strip()
    if ours:
        item.written_linkedin = [item.linkedin_note, item.linkedin_message]
    item.save(update_fields=["linkedin_note", "linkedin_message", "written_linkedin", "updated_at"])


def changed_by_them(item: QueueItem) -> bool:
    now = [item.linkedin_note, item.linkedin_message]
    return any(now) and now != item.written_linkedin


def material(item: QueueItem) -> str:
    workspace, person, audience = item.workspace, item.person, item.audience
    lines = [f"PRODUCT: {workspace.name}", workspace.about, "", "FACTS:"]
    lines += [f"- {fact.text}" for fact in workspace.facts.all()] or ["- none"]
    if audience:
        lines += ["", f"BUYERS: {audience.name}. Problem: {audience.problem} What we offer them: {audience.offer}"]
    lines += ["", f"PERSON: {person.name}, {person.role} at {person.company}", f"Company: {person.about}"]
    lines += [f"{label}: {text}" for label, text in (("Headline", person.headline), ("Bio", person.bio)) if text]
    return "\n".join(lines)


def voice(workspace: Workspace) -> str:
    rules = [("Tone", workspace.tone), ("Never say", workspace.never_say)]
    lines = [f"- {label}: {text}" for label, text in rules if text]
    return "\n".join(["\n\nThe maker's own wishes for the writing:", *lines]) if lines else ""


def usable(answer: dict | None, source: str) -> tuple[str, str] | None:
    note, message = (clean((answer or {}).get(key), 2000) for key in ("note", "message"))
    made_up = set(re.findall(r"\d+", f"{note} {message}")) - set(re.findall(r"\d+", source))
    if not note or not message or len(note) > NOTE or len(message) > MESSAGE or made_up:
        return None
    return note, message


def write(item: QueueItem) -> None:
    """For people without an agent. Costs us a tenth of a cent, so it takes no credits."""
    check_open(item)
    if was_reached(item) or item.linkedin_note or item.linkedin_message:
        raise HttpError(400, "There's something written already.")
    user = item.workspace.owner
    day = f"linkedin-notes:{user.id}:{timezone.now():%Y-%m-%d}"
    cache.add(day, 0, 60 * 60 * 25)
    most = usage.a_day(user, WRITTEN_A_DAY)
    if cache.incr(day) > most:
        raise HttpError(
            429, f"We can write {most} notes a day for you. Come back tomorrow, or write this one yourself."
        )
    source = material(item)
    for _ in range(2):
        if texts := usable(
            ai.ask_json(WRITE + voice(item.workspace), source, max_tokens=600, by=item.workspace.owner), source
        ):
            return save(item, *texts, ours=True)
    raise HttpError(503, "We couldn't write one just now. Try again, or write it yourself.")
