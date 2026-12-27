import re
import unicodedata
from dataclasses import replace

from celery import shared_task
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts import keys, usage
from apps.workspaces.models import Workspace
from apps.workspaces.reading import read_website
from apps.workspaces.welcome import welcome

from . import finder, icypeas, leads
from .models import Person, QueueItem
from .rules import may_contact


@shared_task
def set_up_workspace(workspace_id: int):
    """Reads the website, then finds the first people to write to."""
    workspace = Workspace.objects.filter(pk=workspace_id, reading=Workspace.Reading.READING).first()
    if workspace is None:
        return
    done = False
    try:
        done = read_website(workspace)
        if done:
            leads.welcome(workspace)
    finally:
        # Whatever happened, never leave the page saying "reading".
        workspace.reading = Workspace.Reading.DONE if done else Workspace.Reading.ASK
        workspace.save(update_fields=["reading"])
    if done:
        welcome(workspace)


@shared_task
def find_first_people(workspace_id: int):
    """After they told us what they sell, because we couldn't read it."""
    workspace = Workspace.objects.filter(pk=workspace_id).first()
    if workspace is None:
        return
    try:
        leads.welcome(workspace)
    finally:
        Workspace.objects.filter(pk=workspace_id).update(reading=Workspace.Reading.DONE)
    welcome(workspace)


def save_found(person: Person, found: finder.Found) -> None:
    person.name = person.name or found.name[:160]
    person.role = person.role or ("Founder" if found.name else "")
    person.about = person.about or (found.about or found.title)[:600]
    if found.email:
        person.email, person.email_status = found.email, found.status
        person.source_url = (found.source_url or person.source_url or f"https://{person.domain}")[:500]
    person.checked_at = timezone.now()
    person.save()


@shared_task
def find_people(workspace_id: int, audience_id: int | None = None):
    workspace = Workspace.objects.select_related("owner").filter(pk=workspace_id).first()
    if workspace is None:
        return
    found, note = 0, "Something went wrong on our side. Try again."
    try:
        found, note = leads.find(workspace, workspace.audiences.filter(pk=audience_id).first())
    except icypeas.IcypeasError as error:
        note = str(error)
    finally:
        leads.ended(workspace, found, note)


def is_theirs(email: str, name: str) -> bool:
    """Whether an address on a site belongs to this person, and not to somebody else there."""
    parts = [part for part in re.split(r"[^a-z]+", unidecoded(name)) if len(part) > 2]
    return any(part in email.split("@")[0] for part in parts)


def unidecoded(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def missing_note(found: finder.Found, name: str, problem: str = "") -> str:
    if found.email:
        return f"We couldn't find {name}'s own address. This is the company's."
    return problem or f"We couldn't find an address for {name}."


def look_for(person: Person, key: str, on_us: bool, icypeas_key: str = "") -> finder.Found:
    """Their website first, because that's free. Then Icypeas, when we know who to look for."""
    searches = on_us and icypeas.available(icypeas_key)
    known = person.name if searches else ""
    found = finder.find(person.domain, "" if known and person.from_icypeas else key)
    name = known or (found.name if searches else "")
    if found.email and finder.is_personal(found.email):
        if not person.name or is_theirs(found.email, person.name):
            return found
        # A colleague's, and the greeting would have the wrong name. Theirs may be there too, or else a shared inbox.
        personal = [e for e in found.published if finder.is_personal(e)]
        theirs = next((e for e in personal if is_theirs(e, person.name)), "")
        found.email = theirs or next((e for e in found.published if e not in personal), "")
        found.source_url = found.published.get(found.email, "")
        found.status = Person.EmailStatus.PUBLISHED if found.email else ""
        if theirs:
            return found
        found.note = missing_note(found, person.name)
    first, _, last = name.partition(" ")
    if not last:
        return found
    problem, email, sure = "", "", False
    try:
        email, sure = icypeas.email_of(first, last, person.domain, key=icypeas_key)
    except icypeas.IcypeasError as error:
        problem = str(error)
    if email:
        status = Person.EmailStatus.CHECKED if sure else Person.EmailStatus.GUESS
        person.from_icypeas = True
        return replace(found, name=name, email=email, status=status, source_url="", note="")
    found.note = missing_note(found, name, problem)
    return found


@shared_task
def find_address(item_id: int):
    item = QueueItem.objects.select_related("person", "workspace__owner").filter(pk=item_id).first()
    if item is None or item.status != QueueItem.Status.FINDING:
        return
    owner, person = item.workspace.owner, item.person
    status, note, kept = QueueItem.Status.NO_EMAIL, "Something went wrong. Try again.", False
    # Before the search can change it: whether credits were taken for this one.
    credits = person.from_icypeas or keys.full(owner, keys.S.ICYPEAS)
    try:
        key = keys.own(owner, keys.S.REOON) or (settings.REOON_API_KEY if owner.paid else "")
        found = look_for(person, key, credits, keys.own(owner, keys.S.ICYPEAS))
        note = found.note
        if not found.email and found.guesses and not credits:
            note = (
                f"{found.name} is the likely person. On the paid plan, or with your own Icypeas key, we find their "
                "address."
            )
        if found.email and not may_contact(item.workspace, found.email, person.domain):
            status, note = QueueItem.Status.SKIPPED, "On your do-not-contact list."
            return
        try:
            with transaction.atomic():
                save_found(person, found)
        except IntegrityError:
            note = "You already have this person."
            return
        if found.email:
            status, kept = QueueItem.Status.WAITING, finder.is_personal(found.email)
    finally:
        if credits and not kept:
            # Nothing found, or only the company's shared inbox.
            usage.give_back(owner, usage.Kind.EMAILS, usage.price("email"))
        # Only if it's still looking: it may have been blocked meanwhile.
        QueueItem.objects.filter(pk=item_id, status=QueueItem.Status.FINDING).update(status=status, note=note[:300])
