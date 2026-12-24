"""Get started: the few steps that show a new account what this is for."""

from django.db import transaction
from ninja.errors import HttpError

from apps.outreach.models import QueueItem
from apps.reddit.models import Post

from .models import Workspace

ESSENTIAL = ["buyers", "agent", "email", "reply"]
OPTIONAL = ["address"]


def seen(workspace: Workspace) -> set[str]:
    """What we can tell is done from their data."""
    sent = [QueueItem.Status.SENT, QueueItem.Status.REPLIED]
    checks = {
        "buyers": workspace.audiences_confirmed,
        "email": workspace.items.filter(status__in=sent).exists(),
        "reply": workspace.reddit_posts.filter(status=Post.Status.REPLIED).exists(),
        "agent": workspace.connections.exists(),
        "address": bool(workspace.postal_address),
    }
    return {key for key, done in checks.items() if done}


def steps(workspace: Workspace) -> list[dict]:
    done = seen(workspace)
    # Nothing to reply to once they hid both.
    left_out = {"reply"} if {"reddit", "x"} <= set(workspace.hidden_pages) else set()
    return [
        {
            "key": key,
            "optional": key in OPTIONAL,
            "seen": key in done,
            "done": key in done or key in workspace.steps_ticked,
        }
        for key in [*ESSENTIAL, *OPTIONAL]
        if key not in left_out
    ]


@transaction.atomic
def tick(workspace: Workspace, key: str, done: bool) -> None:
    if key not in [*ESSENTIAL, *OPTIONAL]:
        raise HttpError(404, "There is no such step.")
    workspace = Workspace.objects.select_for_update().get(pk=workspace.pk)
    others = [ticked for ticked in workspace.steps_ticked if ticked != key]
    workspace.steps_ticked = [*others, key] if done else others
    workspace.save(update_fields=["steps_ticked"])
