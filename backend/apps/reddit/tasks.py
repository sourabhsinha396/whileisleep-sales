import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from . import services
from .models import Post, Search

log = logging.getLogger(__name__)
KEEP_FOR = timedelta(days=30)


@shared_task
def search_reddit(search_id: int):
    # A task may be handed out twice. We only pay once.
    if not Search.objects.filter(pk=search_id, status=Search.Status.STARTED).update(status=Search.Status.LOOKING):
        return
    search = Search.objects.select_related("workspace__owner").get(pk=search_id)
    if search.workspace is None:
        return
    try:
        services.find(search)
    except Exception:
        log.exception("Search %s failed", search_id)
        services.settle(search)
        Search.objects.filter(pk=search_id).update(
            status=Search.Status.FAILED, note="Something went wrong on our side. Try again."
        )


@shared_task
def forget_old_posts():
    """Other people's posts don't stay with us for good. Theirs, once answered, do."""
    Post.objects.filter(created_at__lte=timezone.now() - KEEP_FOR).exclude(status=Post.Status.REPLIED).delete()
