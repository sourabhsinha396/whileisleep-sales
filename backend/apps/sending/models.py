from django.db import models
from django.db.models import Q

from apps.outreach.models import QueueItem
from apps.workspaces.models import Workspace
from config.fields import EncryptedTextField


class Mailbox(models.Model):
    """The customer's own email account that a product's emails go out from. We may send with it, never read it."""

    class Mode(models.TextChoices):
        ASK = "ask", "A person approves"
        AUTO = "auto", "Autopilot"

    workspace = models.OneToOneField(Workspace, on_delete=models.CASCADE, related_name="mailbox")
    email = models.EmailField()
    # Gmail and Outlook.com: someone's own account, not a company's.
    personal = models.BooleanField(default=False)
    refresh_token = EncryptedTextField()

    mode = models.CharField(max_length=10, choices=Mode, default=Mode.ASK)
    # When they said they understand what autopilot can do.
    understood_at = models.DateTimeField(null=True, blank=True)
    paused = models.BooleanField(default=False)
    # Why we stopped by ourselves. Shown to them.
    problem = models.CharField(max_length=300, blank=True)
    # Google asked us to slow down.
    rest_until = models.DateTimeField(null=True, blank=True)

    daily_limit = models.PositiveSmallIntegerField(default=10)
    timezone = models.CharField(max_length=60, default="UTC")
    from_hour = models.PositiveSmallIntegerField(default=9)
    to_hour = models.PositiveSmallIntegerField(default=17)
    weekends = models.BooleanField(default=False)
    connected_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"mailbox {self.pk}"


class Send(models.Model):
    """One email on its way out. It keeps the words that were approved."""

    class Kind(models.TextChoices):
        FIRST = "first", "First email"
        FOLLOW_UP = "follow_up", "Follow-up"

    class Status(models.TextChoices):
        PROPOSED = "proposed", "Their agent asks"
        PLANNED = "planned", "Has a time"
        SENDING = "sending", "Handed to Google"
        SENT = "sent", "Sent"
        FAILED = "failed", "Not sent"
        CANCELLED = "cancelled", "Taken back"

    ACTIVE = [Status.PROPOSED, Status.PLANNED, Status.SENDING]

    item = models.ForeignKey(QueueItem, on_delete=models.CASCADE, related_name="sends")
    kind = models.CharField(max_length=10, choices=Kind)
    status = models.CharField(max_length=10, choices=Status)
    subject = models.CharField(max_length=300, blank=True)
    body = models.TextField(blank=True)
    # The account it leaves from. Kept here, because the limits outlive a mailbox that is connected again.
    sender = models.EmailField(blank=True)
    # As asked for. We choose the time itself.
    not_before = models.DateTimeField(null=True, blank=True)
    send_at = models.DateTimeField(null=True, blank=True)
    # When someone last looked and found no answer. A follow-up needs this.
    no_answer_at = models.DateTimeField(null=True, blank=True)
    by_agent = models.BooleanField(default=False)
    started_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    bounced_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)
    # Google's id, and our own for the address line replies refer to.
    thread_id = models.CharField(max_length=64, blank=True)
    message_id = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["send_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["item"], condition=Q(status__in=["proposed", "planned", "sending"]), name="one_send_at_a_time"
            )
        ]
        indexes = [models.Index(fields=["status", "send_at"]), models.Index(fields=["sender", "sent_at"])]

    def __str__(self):
        return f"{self.kind} {self.status} {self.pk}"
