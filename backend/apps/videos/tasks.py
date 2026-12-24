from datetime import timedelta

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.workspaces.models import Workspace

from .models import Channel, Topic, Video
from .services import (
    MAX_TOPICS,
    fill_welcome,
    outliers,
    read_channel,
    read_topic,
    suggested_topics,
    youtube_for,
)
from .youtube import UsedUp, YouTubeError

REFRESH_AFTER = timedelta(days=7)
# Within a day a search finds the same again.
NEW_AFTER = timedelta(days=1)
# YouTube lets us keep what it told us for 30 days. This leaves a day to spare.
KEEP_FOR = timedelta(days=29)


WELCOME_TAKES = 60 * 5


def start_welcome(workspace: Workspace) -> None:
    # Ends by itself if the worker dies.
    cache.set(f"finding-videos:{workspace.pk}", True, WELCOME_TAKES)
    find_first_videos.delay_on_commit(workspace.pk)


def finding(workspace: Workspace) -> bool:
    waits = workspace.reading == Workspace.Reading.READING and not workspace.owner.welcomed_at
    return waits or bool(cache.get(f"finding-videos:{workspace.pk}"))


@shared_task
def find_first_videos(workspace_id: int):
    workspace = Workspace.objects.filter(pk=workspace_id).first()
    # A task may be handed out twice.
    if workspace is None or workspace.topics.exists():
        return
    try:
        fill_welcome(workspace)
    finally:
        cache.delete(f"finding-videos:{workspace_id}")


def refreshing(workspace: Workspace) -> bool:
    return bool(cache.get(f"refreshing-videos:{workspace.pk}"))


def refresh_if_old(workspace: Workspace) -> None:
    """Reads again what is a week old, when someone looks. Nobody pays for accounts that nobody opens."""
    if not keys.full(workspace.owner, keys.S.YOUTUBE):
        return
    # A visit doesn't use up the month's searches, unless there is nothing left to show.
    topics = not outliers(workspace).exists()
    if not old(workspace, REFRESH_AFTER, topics):
        return
    # After a failure, not again on every visit.
    if not cache.add(f"tried-refreshing:{workspace.pk}", True, 60 * 60):
        return
    if not outliers(workspace).exists():
        # They were away for a month, so there is nothing to show until this is done.
        cache.set(f"finding-videos:{workspace.pk}", True, WELCOME_TAKES)
    start_refresh(workspace, REFRESH_AFTER, topics=topics)


def find_new(workspace: Workspace) -> None:
    """Their click: searches one more of the topics that fit the product, and what wasn't read today."""
    youtube_for(workspace.owner)
    searches = usage.enough(workspace.owner, usage.Kind.YOUTUBE, usage.price("youtube"))
    room = searches and workspace.topics.count() < MAX_TOPICS
    topic = next(iter(suggested_topics(workspace)), None) if room else None
    if not topic and not old(workspace, NEW_AFTER, searches):
        if not searches:
            raise HttpError(400, usage.too_few(workspace.owner, usage.price("youtube")))
        raise HttpError(400, "You've searched all of these today. Add another topic, or look again tomorrow.")
    start_refresh(workspace, NEW_AFTER, topic, searches)


def old(workspace: Workspace, age: timedelta, topics: bool = True) -> list:
    """The topics and channels that weren't read for this long."""
    due = {"read_at__lte": timezone.now() - age}
    return [
        *(workspace.topics.filter(**due).order_by("read_at", "id") if topics else []),
        *workspace.channels.filter(watched=True, **due),
    ]


def start_refresh(workspace: Workspace, age: timedelta, topic: str | None = None, topics: bool = True) -> None:
    if cache.add(f"refreshing-videos:{workspace.pk}", True, WELCOME_TAKES):
        refresh_videos.delay_on_commit(workspace.pk, int(age.total_seconds()), topic, topics)


@shared_task
def refresh_videos(workspace_id: int, age: int, topic: str | None = None, topics: bool = True):
    workspace = Workspace.objects.select_related("owner").filter(pk=workspace_id).first()
    if workspace is None:
        return
    note = ""
    try:
        first = [Topic(workspace=workspace, text=topic)] if topic else []
        for thing in [*first, *old(workspace, timedelta(0, age), topics)]:
            try:
                youtube = youtube_for(workspace.owner)
                if isinstance(thing, Topic):
                    read_topic(thing, youtube)
                else:
                    read_channel(workspace, youtube, youtube.find(thing.youtube_id))
            except UsedUp as error:
                note = str(error)[:300]
            except (YouTubeError, HttpError) as error:
                note = str(error)[:300]
                type(thing).objects.filter(pk=thing.pk).update(problem=note)
    finally:
        cache.set(f"refresh-note:{workspace_id}", note, 60 * 60)
        cache.delete_many([f"finding-videos:{workspace_id}", f"refreshing-videos:{workspace_id}"])


@shared_task
def forget_old_videos():
    """Daily, and free: drops what we may no longer keep."""
    Video.objects.filter(read_at__lte=timezone.now() - KEEP_FOR).delete()
    Channel.objects.filter(watched=False, videos=None).delete()
