"""Who may be written to, and who may see an address."""

import re

from django.db import transaction

from apps.workspaces.models import Workspace

from .models import DoNotContact, Person, QueueItem, Removal, fingerprint

# Left over from a template: {{first_name}}, {company}, [Company], [Your Name], <name>.
PLACEHOLDER = re.compile(
    r"\{\{[^{}\n]*\}\}|\{[A-Za-z_][\w ]{0,30}\}|\[[A-Za-z][A-Za-z' ]{1,30}\]|<[A-Za-z_][\w ]{0,30}>"
)
LINK = re.compile(r"https?://|\bwww\.", re.IGNORECASE)
# A cold email that long isn't read. Follow-ups and first emails alike.
MOST_WORDS, MOST_LINKS = 250, 1


def problems(*texts: str) -> list[str]:
    """What would embarrass the sender. Plain rules, so they cost nothing and never change their mind."""
    text, found = "\n".join(t for t in texts if t), []
    if left := list(dict.fromkeys(PLACEHOLDER.findall(text))):
        found.append(f"It still has a placeholder: {', '.join(left[:3])}.")
    if len(LINK.findall(text)) > MOST_LINKS:
        found.append("It has more than one link, which mail providers treat as advertising.")
    if (count := len(text.split())) > MOST_WORDS:
        found.append(f"It has {count} words. Keep it under {MOST_WORDS}.")
    return found


def removed(*values: str) -> bool:
    return Removal.objects.filter(fingerprint__in=[fingerprint(v) for v in values if v]).exists()


def may_contact(workspace: Workspace, email: str, domain: str = "") -> bool:
    email = email.lower()
    host = email.split("@")[-1] if email else domain
    values = [v for v in {email, host, domain} if v]
    return not removed(*values) and not workspace.do_not_contact.filter(value__in=values).exists()


@transaction.atomic
def block(workspace: Workspace, value: str) -> DoNotContact:
    """Also takes whoever it matches out of the queue, and stops following up."""
    value = value.strip().lower()
    entry, _ = DoNotContact.objects.get_or_create(workspace=workspace, value=value)
    field = "person__email__iexact" if "@" in value else "person__domain"
    workspace.items.filter(
        status__in=[
            QueueItem.Status.LEAD,
            QueueItem.Status.WAITING,
            QueueItem.Status.FINDING,
            QueueItem.Status.NO_EMAIL,
        ],
        **{field: value},
    ).update(status=QueueItem.Status.SKIPPED)
    workspace.items.filter(status=QueueItem.Status.SENT, **{field: value}).update(follow_up_at=None)
    return entry


@transaction.atomic
def forget(value: str) -> int:
    """Someone asked to be removed: deletes them everywhere and never lets them back in. Returns how many."""
    value = value.strip().lower()
    Removal.objects.get_or_create(fingerprint=fingerprint(value))
    field = "email__iexact" if "@" in value else "domain"
    people = Person.objects.filter(**{field: value})
    count = people.count()
    people.delete()
    return count


def sees_address(item: QueueItem, paid: bool) -> bool:
    return paid or item.is_first or item.person.workspace_id is not None


def mask(email: str) -> str:
    """'anna@shop.com' -> 'a****@shop.com'"""
    name, _, host = email.partition("@")
    return f"{name[:1]}****@{host}" if host else ""


def source_note(person: Person) -> str:
    """Goes above the footer of a first email. Icypeas wants people to know where we got their details."""
    return "I found your work details through Icypeas." if person.from_icypeas else ""


def footer(workspace: Workspace) -> str:
    """Goes under every email: who is writing, from where, and how to stop it."""
    lines = [workspace.postal_address, "Not relevant? Reply no and I won't write again."]
    return "\n".join(line for line in lines if line)
