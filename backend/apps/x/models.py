from django.db import models

from apps.workspaces.models import Workspace


class XSearch(models.Model):
    """A topic to look for on X, or an account to follow there. Read only when they ask, because each look costs us."""

    class Kind(models.TextChoices):
        TOPIC = "topic", "Topic"
        ACCOUNT = "account", "Account"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="x_searches")
    kind = models.CharField(max_length=10, choices=Kind)
    # The words, or the account's name without the @.
    text = models.CharField(max_length=100)
    # On an account.
    author_id = models.CharField(max_length=30, blank=True)
    author = models.CharField(max_length=200, blank=True)
    avatar_url = models.URLField(max_length=500, blank=True)
    followers = models.BigIntegerField(null=True, blank=True)
    read_at = models.DateTimeField()
    # Why the last look didn't work.
    problem = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text


class XPost(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="x_posts")
    search = models.ForeignKey(XSearch, on_delete=models.CASCADE, related_name="posts")
    x_id = models.CharField(max_length=30)
    text = models.TextField()
    # Known on an account's posts only.
    handle = models.CharField(max_length=30, blank=True)
    author = models.CharField(max_length=200, blank=True)
    avatar_url = models.URLField(max_length=500, blank=True)
    followers = models.BigIntegerField(null=True, blank=True)
    published_at = models.DateTimeField()
    views = models.BigIntegerField()
    likes = models.BigIntegerField()
    replies = models.BigIntegerField()
    # On an account's posts: what its others usually get. None: too few to tell, or found by a topic.
    usual_views = models.BigIntegerField(null=True, blank=True)
    times_usual = models.FloatField(null=True, blank=True)
    read_at = models.DateTimeField()

    class Meta:
        ordering = ["-views", "id"]
        constraints = [models.UniqueConstraint(fields=["workspace", "x_id"], name="one_x_post_per_workspace")]

    def __str__(self):
        return self.text[:80]


class XDraft(models.Model):
    """Something they could post themselves: a post of their own, or a reply to the one it comes from."""

    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        REMOVED = "removed", "Removed"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="x_drafts")
    is_reply = models.BooleanField(default=False)
    text = models.TextField()
    # Where it comes from. Kept as an id and a name, because the post itself may only stay for a month.
    source_id = models.CharField(max_length=30, blank=True)
    source_handle = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.WAITING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["workspace", "status"])]

    def __str__(self):
        return self.text[:80]
