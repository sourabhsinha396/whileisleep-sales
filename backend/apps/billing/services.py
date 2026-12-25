"""Who has which paid plan.

Dodo decides, and we ask it: when someone comes back from paying or opens the Plan page, and from a job for those who
never came back and for renewals. Nothing in the address they return to is trusted. A webhook, once there is one, only
has to call `sync` or `find_payments` to do the same sooner.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.accounts.models import User

from . import dodo
from .models import Checkout, Subscription

log = logging.getLogger(__name__)
# A payment page stays open for a day, and a payment that began on it can end a bit later.
CHECKOUT_LIFE = timedelta(days=2)


class AlreadyPaid(Exception):
    pass


def available() -> bool:
    return bool(settings.DODO_API_KEY and settings.DODO_PRODUCT_ID)


def current(user: User) -> Subscription | None:
    """The one they have, or had last."""
    rows = list(user.subscriptions.all())
    rank = {Subscription.Status.ACTIVE: 0, **dict.fromkeys(Subscription.OPEN[1:], 1)}
    return min(rows, key=lambda s: rank.get(s.status, 2), default=None)


def checkout_url(user: User, back: str) -> str:
    # They may have paid on a page they never came back from. Then they mustn't pay twice.
    find_payments(user)
    user.refresh_from_db()
    subscription = current(user)
    if user.paid or (subscription and subscription.status in Subscription.OPEN):
        raise AlreadyPaid
    customer = {"email": user.email, "name": user.name or user.email}
    if subscription:
        customer = {"customer_id": subscription.customer_id}
    session_id, url = dodo.create_checkout(
        settings.DODO_PRODUCT_ID, customer, f"{back}/paid", f"{back}/settings?tab=plan"
    )
    Checkout.objects.create(user=user, session_id=session_id)
    return url


def find_payments(user: User) -> None:
    """Looks at the payment pages we opened for them, and turns the plan on if one was paid."""
    recent = user.checkouts.filter(done=False, created_at__gt=timezone.now() - CHECKOUT_LIFE)
    for checkout in recent.order_by("-created_at")[:10]:
        if (subscription_id := dodo.paid_subscription(checkout.session_id)) and sync(user, subscription_id):
            Checkout.objects.filter(pk=checkout.pk).update(done=True)


def sync(user: User, subscription_id: str) -> bool:
    """Copies a subscription of theirs from Dodo. False if it isn't for our plan or not running yet."""
    data = dodo.subscription(subscription_id)
    ours = available() and data.get("product_id") == settings.DODO_PRODUCT_ID
    if not ours or data.get("status") == Subscription.Status.PENDING:
        return False
    with transaction.atomic():
        User.objects.select_for_update().get(pk=user.pk)
        Subscription.objects.update_or_create(
            provider_id=subscription_id,
            defaults={
                "user": user,
                "customer_id": data["customer"]["customer_id"],
                "status": data["status"],
                "next_billing_at": parse_datetime(data["next_billing_date"]),
                "cancels": bool(data.get("cancel_at_next_billing_date")),
            },
        )
        # Accounts we set to paid by hand have no subscription, so they never get here.
        user.paid = user.subscriptions.filter(status=Subscription.Status.ACTIVE).exists()
        user.save(update_fields=["paid"])
    return True


def refresh(user: User) -> None:
    """Brings here what changed at Dodo. What we knew stays when Dodo doesn't answer."""
    if not available():
        return
    try:
        for subscription in user.subscriptions.filter(status__in=Subscription.OPEN):
            sync(user, subscription.provider_id)
        find_payments(user)
    except dodo.DodoError as error:
        log.warning("Dodo: %s", error)
