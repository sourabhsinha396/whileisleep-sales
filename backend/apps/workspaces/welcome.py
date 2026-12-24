"""What a new account finds on the YouTube, Reddit and X pages, on any plan, before it adds a key or pays."""

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.accounts.models import User

from .models import Workspace


def welcome(workspace: Workspace) -> bool:
    """Once per account. With our keys, so a wave of signups can only cost us so much a day."""
    from apps.reddit import services as reddit
    from apps.videos import tasks as videos
    from apps.x import tasks as x

    if workspace.owner.welcomed_at:
        return False
    day = f"welcomes:{timezone.now():%Y-%m-%d}"
    cache.add(day, 0, 60 * 60 * 25)
    if cache.incr(day) > settings.WELCOMES_PER_DAY:
        return False
    # Two workspaces finishing at once must not both get it.
    if not User.objects.filter(pk=workspace.owner_id, welcomed_at=None).update(welcomed_at=timezone.now()):
        return False
    if settings.YOUTUBE_API_KEY:
        videos.start_welcome(workspace)
    reddit.start_welcome(workspace)
    x.start_welcome(workspace)
    return True
