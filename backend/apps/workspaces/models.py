import secrets

from django.conf import settings
from django.db import models


def new_key():
    return secrets.token_hex(5)


class ReplyLength(models.TextChoices):
    SHORT = "short"
    MEDIUM = "medium"
    DETAILED = "detailed"


class MailApp(models.TextChoices):
    """What "Open in email" opens."""

    DEVICE = "device"
    GMAIL = "gmail"


class Workspace(models.Model):
    """One product being promoted. Everything here is private to its owner."""

    class Reading(models.TextChoices):
        READING = "reading", "Reading"
        DONE = "done", "Done"
        # No website, or one we couldn't read: we ask instead.
        ASK = "ask", "Ask"

    key = models.CharField(max_length=10, unique=True, default=new_key, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workspaces")
    name = models.CharField(max_length=120)
    website = models.CharField(max_length=255, blank=True)
    reading = models.CharField(max_length=10, choices=Reading, default=Reading.READING)
    reading_since = models.DateTimeField(auto_now_add=True)

    about = models.TextField(blank=True)
    where = models.CharField(max_length=300, blank=True)
    competitors = models.CharField(max_length=300, blank=True)
    keywords = models.JSONField(default=list)
    # What their buyers would search for on YouTube.
    video_topics = models.JSONField(default=list, blank=True)
    audiences_confirmed = models.BooleanField(default=False)
    # Steps of Get started that they ticked themselves.
    steps_ticked = models.JSONField(default=list, blank=True)

    sender_name = models.CharField(max_length=120, blank=True)
    # Where they write from by hand. A mail link can't carry it, a Gmail link can.
    sender_email = models.CharField(max_length=254, blank=True)
    mail_app = models.CharField(max_length=10, choices=MailApp, default=MailApp.DEVICE)
    # Commercial email must carry one in the US and elsewhere.
    postal_address = models.CharField(max_length=300, blank=True)
    tone = models.CharField(max_length=300, blank=True)
    never_say = models.CharField(max_length=500, blank=True)
    # What they want their own agent to do, in their words. Only the agent reads it.
    agent_instructions = models.TextField(blank=True)
    # How their Reddit replies are written, by us and by their agent.
    reply_length = models.CharField(max_length=10, choices=ReplyLength, default=ReplyLength.SHORT)
    reply_instructions = models.TextField(blank=True)
    # Pages they took out of the menu because they don't use them: youtube, reddit or x.
    hidden_pages = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.name


class Audience(models.Model):
    """A group of buyers."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="audiences")
    name = models.CharField(max_length=160)
    problem = models.CharField(max_length=500, blank=True)
    offer = models.CharField(max_length=500, blank=True)
    role = models.CharField(max_length=160, blank=True)
    not_fit = models.CharField(max_length=500, blank=True)
    keywords = models.JSONField(default=list)
    # Where and how big their companies are. Empty: anywhere, any size. Two-letter codes.
    countries = models.JSONField(default=list, blank=True)
    size_min = models.PositiveIntegerField(null=True, blank=True)
    size_max = models.PositiveIntegerField(null=True, blank=True)
    # They pay for it for their company or own business. If not, email at work isn't how to reach them.
    for_work = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class Fact(models.Model):
    """Something true about the product. Emails may only state numbers found here."""

    class Kind(models.TextChoices):
        PRICING = "pricing", "Pricing"
        CAPABILITY = "capability", "What it does"
        PROOF = "proof", "Proof"
        PROCESS = "process", "How it works"

    class Origin(models.TextChoices):
        WEBSITE = "website", "From the website"
        AGENT = "agent", "From your agent"
        PERSON = "person", "From you"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="facts")
    kind = models.CharField(max_length=20, choices=Kind)
    text = models.CharField(max_length=500)
    origin = models.CharField(max_length=20, choices=Origin, default=Origin.PERSON)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text[:60]
