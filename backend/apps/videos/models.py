from django.db import models

from apps.outreach.models import Outcome
from apps.workspaces.models import Workspace


class Topic(models.Model):
    """Something their buyers look for on YouTube, searched again when they come back after a week."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="topics")
    text = models.CharField(max_length=100)
    read_at = models.DateTimeField()
    # Why the last look didn't work.
    problem = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text


class Channel(models.Model):
    """A YouTube channel, one row per workspace."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="channels")
    youtube_id = models.CharField(max_length=24)
    title = models.CharField(max_length=200)
    handle = models.CharField(max_length=100, blank=True)
    avatar_url = models.URLField(max_length=500, blank=True)
    subscribers = models.BigIntegerField(null=True, blank=True)
    # Added by them, such as a competitor. The others are here because a topic found one of their videos.
    watched = models.BooleanField(default=False)
    read_at = models.DateTimeField()
    problem = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["title", "id"]
        constraints = [models.UniqueConstraint(fields=["workspace", "youtube_id"], name="one_channel_per_workspace")]

    def __str__(self):
        return self.title


class Video(models.Model):
    channel = models.ForeignKey(Channel, on_delete=models.CASCADE, related_name="videos")
    # The search that found it. None: it's one of a watched channel's latest.
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, null=True, blank=True, related_name="videos")
    youtube_id = models.CharField(max_length=20)
    title = models.CharField(max_length=300)
    thumbnail_url = models.URLField(max_length=500, blank=True)
    published_at = models.DateTimeField()
    is_short = models.BooleanField(default=False)
    views = models.BigIntegerField()
    # What this channel's other videos of the same length usually get. None: too few to tell.
    usual_views = models.BigIntegerField(null=True, blank=True)
    times_usual = models.FloatField(null=True, blank=True)
    # On the ones we picked for a new account: why it's here.
    why = models.CharField(max_length=300, blank=True)
    # Left out of those because it doesn't fit the product. Kept, so the next search doesn't bring it back.
    hidden = models.BooleanField(default=False)
    read_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["channel", "youtube_id"], name="one_video_per_channel")]
        indexes = [models.Index(fields=["channel", "times_usual"])]

    def __str__(self):
        return self.title[:80]


class Idea(models.Model):
    """A video they could make for their product."""

    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        MAKING = "making", "Making it"
        MADE = "made", "Made it"
        SKIPPED = "skipped", "Skipped"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="ideas")
    # The videos it comes from. The idea stays when they go.
    videos = models.ManyToManyField(Video, related_name="ideas", blank=True)
    title = models.CharField(max_length=100)
    hook = models.CharField(max_length=500, blank=True)
    outline = models.TextField(blank=True)
    why = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.WAITING)
    reason = models.CharField(max_length=20, choices=Outcome.Reason, blank=True)
    link = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["workspace", "status"])]

    def __str__(self):
        return self.title
