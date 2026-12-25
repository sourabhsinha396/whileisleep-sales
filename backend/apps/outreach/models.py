import hashlib

from django.db import models
from django.db.models import Q
from django.db.models.functions import Now
from django.utils import timezone

from apps.workspaces.models import Audience, Workspace


class Person(models.Model):
    """Someone at a company, with their public work details.

    Without a workspace, everyone's searches can show them. With one, that workspace added them, and nobody else may
    ever see them.
    """

    class EmailStatus(models.TextChoices):
        PUBLISHED = "published", "Published on their site"
        CHECKED = "checked", "Checked"
        GUESS = "guess", "Not checked"
        GIVEN = "given", "Added by you"

    workspace = models.ForeignKey(Workspace, null=True, blank=True, on_delete=models.CASCADE, related_name="people")
    name = models.CharField(max_length=160, blank=True)
    role = models.CharField(max_length=160, blank=True)
    company = models.CharField(max_length=200)
    domain = models.CharField(max_length=255)
    about = models.CharField(max_length=600, blank=True)
    country = models.CharField(max_length=80, blank=True)
    # What they say about themselves on LinkedIn, and how many people work at the company.
    linkedin = models.URLField(max_length=500, blank=True)
    headline = models.CharField(max_length=300, blank=True)
    bio = models.CharField(max_length=1000, blank=True)
    company_size = models.PositiveIntegerField(null=True, blank=True)
    email = models.EmailField(blank=True)
    email_status = models.CharField(max_length=20, choices=EmailStatus, blank=True)
    # Then the first email has to say so.
    from_icypeas = models.BooleanField(default=False)
    # The public page their address came from.
    source_url = models.URLField(max_length=500, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["domain"], condition=Q(workspace=None), name="one_shared_person_per_site"),
            models.UniqueConstraint(fields=["workspace", "domain", "email"], name="one_added_person_per_address"),
        ]

    def __str__(self):
        return self.name or self.company


def fingerprint(value: str) -> str:
    return hashlib.sha256(value.strip().lower().encode()).hexdigest()


class GuessTally(models.Model):
    """How often checking likely addresses at Reoon finds one, a day. A lookup tries up to two, at about $0.0012 each,
    and one that is confirmed saves a search at Icypeas, at about $0.01. Worth it when `confirmed` is more than a
    quarter of `checks`."""

    # As text, such as 2026-12-24, so that the admin can search for a month.
    day = models.CharField(max_length=10, unique=True)
    lookups = models.PositiveIntegerField(default=0)
    checks = models.PositiveIntegerField(default=0)
    confirmed = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-day"]

    def __str__(self):
        return f"{self.day}: {self.confirmed} of {self.lookups} lookups, {self.checks} checks"

    @classmethod
    def add(cls, checks: int, confirmed: bool) -> None:
        if not checks:
            return
        row, _ = cls.objects.get_or_create(day=timezone.now().date().isoformat())
        cls.objects.filter(pk=row.pk).update(
            lookups=models.F("lookups") + 1,
            checks=models.F("checks") + checks,
            confirmed=models.F("confirmed") + int(confirmed),
        )


class Removal(models.Model):
    """An address or site whose owner asked us to forget them. Kept as a fingerprint, so that we can recognise it
    without still holding it."""

    fingerprint = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.fingerprint[:12]


class DoNotContact(models.Model):
    """An address, or a whole site, that this workspace must never write to."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="do_not_contact")
    value = models.CharField(max_length=255)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["workspace", "value"], name="one_entry_per_value")]

    def __str__(self):
        return self.value


class QueueItem(models.Model):
    """One thing for the person to do. Only emails for now; videos and Reddit posts will be other kinds."""

    class Kind(models.TextChoices):
        EMAIL = "email", "Email"

    class ReplyKind(models.TextChoices):
        INTERESTED = "interested", "Interested"
        QUESTION = "question", "Has a question"
        OBJECTION = "objection", "Has a doubt"
        WRONG_PERSON = "wrong_person", "Wrong person"

    class Status(models.TextChoices):
        LEAD = "lead", "Found, without an address"
        FINDING = "finding", "Looking for an address"
        NO_EMAIL = "no_email", "No address found"
        WAITING = "waiting", "Waiting for you"
        SENT = "sent", "Sent"
        REPLIED = "replied", "Replied"
        NOT_INTERESTED = "not_interested", "Not interested"
        SKIPPED = "skipped", "Skipped"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="items")
    kind = models.CharField(max_length=20, choices=Kind, default=Kind.EMAIL)
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="items")
    audience = models.ForeignKey(Audience, null=True, blank=True, on_delete=models.SET_NULL, related_name="items")
    status = models.CharField(max_length=20, choices=Status, default=Status.WAITING)
    reason = models.CharField(max_length=400, blank=True)
    # What went wrong or was left undone while looking for the address.
    note = models.CharField(max_length=300, blank=True)
    score = models.PositiveSmallIntegerField(default=0)
    is_sample = models.BooleanField(default=False)
    # The account's first email: its address is shown in full on any plan.
    is_first = models.BooleanField(default=False)
    later_until = models.DateTimeField(null=True, blank=True)

    subject = models.CharField(max_length=300, blank=True)
    body = models.TextField(blank=True)
    follow_up = models.TextField(blank=True)
    # As it was written for them, to learn from what they change.
    written_subject = models.CharField(max_length=300, blank=True)
    written_body = models.TextField(blank=True)

    # `follow_up` is the next one to send. When it's due, and how many went out before it.
    written_follow_up = models.TextField(blank=True)
    follow_up_at = models.DateTimeField(null=True, blank=True)
    follow_ups_sent = models.PositiveSmallIntegerField(default=0)

    # Sent by hand on LinkedIn: a note with the request to connect, and a message once they accept.
    linkedin_note = models.CharField(max_length=300, blank=True)
    linkedin_message = models.TextField(blank=True)
    # Both as we or their agent wrote them.
    written_linkedin = models.JSONField(default=list, blank=True)
    linkedin_at = models.DateTimeField(null=True, blank=True)
    linkedin_messaged_at = models.DateTimeField(null=True, blank=True)

    # What they answered, in their agent's words, and the answer drafted for it. Sent by hand.
    reply_kind = models.CharField(max_length=20, choices=ReplyKind, blank=True)
    reply_said = models.CharField(max_length=400, blank=True)
    answer = models.TextField(blank=True)
    # As their agent wrote it, to leave alone what the person changed.
    written_answer = models.TextField(blank=True)
    meeting_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_first", "-score", "id"]
        constraints = [models.UniqueConstraint(fields=["workspace", "person"], name="one_item_per_person")]
        indexes = [models.Index(fields=["workspace", "status"]), models.Index(fields=["workspace", "follow_up_at"])]

    def __str__(self):
        return f"{self.kind} {self.status} {self.pk}"


class Outcome(models.Model):
    """What the person did with an item. Never edited: undoing adds another."""

    class Action(models.TextChoices):
        SENT = "sent", "Sent"
        FOLLOWED_UP = "followed_up", "Followed up"
        STOP = "stop", "Stop following up"
        CONNECTED = "connected", "Asked to connect on LinkedIn"
        MESSAGED = "messaged", "Sent a message on LinkedIn"
        REPLIED = "replied", "Replied"
        MEETING = "meeting", "Meeting booked"
        NOT_INTERESTED = "not_interested", "Not interested"
        SKIP = "skip", "Skip"
        LATER = "later", "Later"
        UNDO = "undo", "Undo"

    class Reason(models.TextChoices):
        """The menu asks for a bad lead or a bad draft first, and then what about it."""

        NOT_A_FIT = "not_a_fit", "Not a good lead"
        WRONG_COMPANY = "wrong_company", "Wrong company"
        WRONG_PERSON = "wrong_person", "Wrong person"
        BAD_DRAFT = "bad_draft", "Bad draft"
        WRONG_FACTS = "wrong_facts", "Facts are wrong"
        WRONG_TONE = "wrong_tone", "Doesn't sound like me"
        # For video ideas.
        OFF_TOPIC = "off_topic", "Not for my buyers"
        # Not asked anymore.
        NOT_FOR_ME = "not_for_me", "Not for me"

    item = models.ForeignKey(QueueItem, on_delete=models.CASCADE, related_name="outcomes")
    action = models.CharField(max_length=20, choices=Action)
    reason = models.CharField(max_length=20, choices=Reason, blank=True)
    # The follow-up as it was sent, and when it had been due, so that it can be taken back.
    text = models.TextField(blank=True)
    due_before = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.action
