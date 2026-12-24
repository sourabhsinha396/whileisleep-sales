from celery import shared_task
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import User

from . import services
from .models import Subscription


@shared_task
def check_payments():
    """For those who paid and never came back, for moves to Pro, and for plans whose next payment was due."""
    now = timezone.now()
    waiting = Q(checkouts__done=False, checkouts__created_at__gt=now - services.CHECKOUT_LIFE, paid=False)
    due = Q(subscriptions__status__in=Subscription.OPEN, subscriptions__next_billing_at__lt=now)
    moving = Q(subscriptions__moving_up_at__isnull=False)
    for user in User.objects.filter(waiting | due | moving).distinct():
        services.refresh(user)
