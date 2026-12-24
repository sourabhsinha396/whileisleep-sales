from datetime import timedelta

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone
from ninja.errors import HttpError

from apps.workspaces.models import Workspace

from .client import UsedUp, XError
from .models import XPost
from .services import available, claim_free, due, find_first, give_back, on_plan, read, why_not

KEEP_FOR = timedelta(days=30)
TAKES = 10 * 60


def looking(workspace: Workspace) -> bool:
    """Also while we read a new account's website, before its first posts."""
    return workspace.reading == Workspace.Reading.READING or bool(cache.get(f"looking-on-x:{workspace.pk}"))


def start(workspace: Workspace) -> None:
    """Their click, or their agent's. Never a schedule and never a visit."""
    if looking(workspace):
        return
    problem = why_not(workspace)
    if problem or not (on_plan(workspace.owner) or claim_free(workspace.owner)):
        raise HttpError(400, problem or "You're already looking.")
    begin(workspace)


def start_welcome(workspace: Workspace) -> None:
    """A new account's 5 posts, before it confirms its email."""
    if available() and claim_free(workspace.owner):
        begin(workspace)


def begin(workspace: Workspace) -> None:
    if cache.add(f"looking-on-x:{workspace.pk}", True, TAKES):
        look.delay_on_commit(workspace.pk)


@shared_task
def look(workspace_id: int):
    workspace = Workspace.objects.select_related("owner").filter(pk=workspace_id).first()
    if workspace is None:
        return
    note, got, paid = "", 0, on_plan(workspace.owner)
    try:
        if paid and workspace.x_searches.exists():
            for search in due(workspace):
                search.workspace = workspace
                try:
                    read(search)
                except UsedUp as error:
                    note = str(error)
                except XError as error:
                    note = str(error)
                    workspace.x_searches.filter(pk=search.pk).update(problem=note)
        else:
            try:
                got = find_first(workspace)
            except XError as error:
                note = str(error)
    finally:
        if not paid and not got:
            give_back(workspace.owner)
        cache.set(f"x-note:{workspace_id}", note, 60 * 60)
        cache.delete(f"looking-on-x:{workspace_id}")


@shared_task
def forget_old_x_posts():
    """Daily, and free: what X told us isn't kept past a month."""
    XPost.objects.filter(read_at__lte=timezone.now() - KEEP_FOR).delete()
