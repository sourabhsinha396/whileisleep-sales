from django.conf import settings
from django.db import models

from apps.workspaces.models import Workspace


class Subreddit(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="subreddits")
    name = models.CharField(max_length=21)
    # What it allows, in their words. Every reply written for it follows this.
    rules = models.CharField(max_length=500, blank=True)
    # Why the last look didn't work.
    problem = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("name"), "workspace", name="one_subreddit_per_workspace"
            )
        ]  # fmt: skip

    def __str__(self):
        return self.name


class Search(models.Model):
    """One look for posts. We pay for each, so these are also what the free plan's limit is counted from."""

    class Status(models.TextChoices):
        STARTED = "started", "Started"
        LOOKING = "looking", "Looking"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    # Outlives the workspace: deleting one doesn't give the free search back.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reddit_searches")
    workspace = models.ForeignKey(Workspace, null=True, on_delete=models.SET_NULL, related_name="reddit_searches")
    status = models.CharField(max_length=10, choices=Status, default=Status.STARTED)
    found = models.PositiveSmallIntegerField(default=0)
    note = models.CharField(max_length=300, blank=True)
    cost_usd = models.DecimalField(max_digits=8, decimal_places=4, default=0)
    # Taken from their month. What we couldn't read is given back.
    credits = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.status} {self.pk}"


class Post(models.Model):
    """A Reddit post worth answering. Who wrote it is never stored."""

    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        REPLIED = "replied", "Replied"
        SKIPPED = "skipped", "Skipped"

    class Reason(models.TextChoices):
        OFF_TOPIC = "off_topic", "Off topic"
        TOO_OLD = "too_old", "Too old"
        AGAINST_RULES = "against_rules", "Against the rules"
        BAD_DRAFT = "bad_draft", "Weak reply"
        NOT_FOR_ME = "not_for_me", "Not for me"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="reddit_posts")
    reddit_id = models.CharField(max_length=20)
    subreddit = models.CharField(max_length=21)
    title = models.CharField(max_length=300)
    body = models.TextField(blank=True)
    url = models.URLField(max_length=500)
    score = models.IntegerField(default=0)
    comments = models.PositiveIntegerField(default=0)
    posted_at = models.DateTimeField()

    why = models.CharField(max_length=300, blank=True)
    # Whether the product is an honest answer here. The others only build a good name.
    mention = models.BooleanField(default=False)
    reply = models.TextField(blank=True)
    # As it was written for them, to learn from what they change.
    written_reply = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.WAITING)
    reason = models.CharField(max_length=20, choices=Reason, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["workspace", "reddit_id"], name="one_post_per_workspace")]
        indexes = [models.Index(fields=["workspace", "status"])]

    def __str__(self):
        return self.title[:80]
