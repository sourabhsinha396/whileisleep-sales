import hashlib

from django.conf import settings
from django.db import models

from apps.workspaces.models import Workspace


def digest(secret: str) -> str:
    """Tokens are long and random, so one fast hash is enough to keep a leaked table useless."""
    return hashlib.sha256(secret.encode()).hexdigest()


class Client(models.Model):
    """An app that registered itself so that people can connect it. Anyone can, under any name."""

    client_id = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    redirect_uris = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Connection(models.Model):
    """One agent that a person let into some of their workspaces."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="connections")
    client_id = models.CharField(max_length=500)
    name = models.CharField(max_length=120)
    workspaces = models.ManyToManyField(Workspace, related_name="connections")
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class Token(models.Model):
    class Kind(models.TextChoices):
        ACCESS = "access", "Access"
        REFRESH = "refresh", "Refresh"

    connection = models.ForeignKey(Connection, on_delete=models.CASCADE, related_name="tokens")
    kind = models.CharField(max_length=10, choices=Kind)
    digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    # A refresh token is swapped for a new one each time.
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.kind} {self.connection_id}"


class Suggestion(models.Model):
    """A change to the product page or the instructions that an agent would make. Nothing changes until the
    person accepts it."""

    class Kind(models.TextChoices):
        AUDIENCE = "audience", "Audience"
        FACT = "fact", "Fact"
        INSTRUCTION = "instruction", "Instruction"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="suggestions")
    kind = models.CharField(max_length=20, choices=Kind)
    fields = models.JSONField()
    why = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.kind} {self.pk}"
