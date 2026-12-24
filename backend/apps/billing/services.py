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
# After this we stop waiting for the payment of a move up.
MOVE_LIFE = timedelta(days=5)


class AlreadyPaid(Exception):
    pass


class CannotChange(Exception):
    pass


def products() -> dict[str, str]:
    """The Dodo product of each plan on sale."""
    if not settings.DODO_API_KEY:
        return {}
    ids = {User.Plan.STARTER: settings.DODO_PRODUCT_ID, User.Plan.PRO: settings.DODO_PRO_PRODUCT_ID}
    return {str(plan): product_id for plan, product_id in ids.items() if product_id}


def available() -> bool:
    return bool(products())


def plan_of(product_id: str | None) -> str:
    """'' for a product that isn't one of our plans."""
    return next((plan for plan, ours in products().items() if ours == product_id), "")


def current(user: User) -> Subscription | None:
    """The one they have, or had last."""
    rows = list(user.subscriptions.all())
    rank = {Subscription.Status.ACTIVE: 0, **dict.fromkeys(Subscription.OPEN[1:], 1)}
    return min(rows, key=lambda s: rank.get(s.status, 2), default=None)


def checkout_url(user: User, back: str, plan: str) -> str:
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
        products()[plan], customer, f"{back}/paid?plan={plan}", f"{back}/settings?tab=plan"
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
    """Copies a subscription of theirs from Dodo. False if it isn't for one of our plans or not running yet."""
    data = dodo.subscription(subscription_id)
    plan = plan_of(data.get("product_id"))
    if not plan or data.get("status") == Subscription.Status.PENDING:
        return False
    with transaction.atomic():
        User.objects.select_for_update().get(pk=user.pk)
        subscription, _ = Subscription.objects.update_or_create(
            provider_id=subscription_id,
            defaults={
                "user": user,
                "customer_id": data["customer"]["customer_id"],
                "plan": plan,
                "next_plan": plan_of((data.get("scheduled_change") or {}).get("product_id")),
                "status": data["status"],
                "next_billing_at": parse_datetime(data["next_billing_date"]),
                "cancels": bool(data.get("cancel_at_next_billing_date")),
            },
        )
        if subscription.moving_up_at and (plan == User.Plan.PRO or failed_to_move(subscription)):
            subscription.moving_up_at = None
            subscription.save(update_fields=["moving_up_at"])
        # Accounts we set to paid by hand have no subscription, so they never get here.
        plans = set(user.subscriptions.filter(status=Subscription.Status.ACTIVE).values_list("plan", flat=True))
        user.paid = bool(plans)
        if plans:
            user.plan = User.Plan.PRO if User.Plan.PRO in plans else User.Plan.STARTER
        user.save(update_fields=["paid", "plan"])
    return True


def failed_to_move(subscription: Subscription) -> bool:
    """Whether the payment for Pro failed, or never came."""
    if subscription.moving_up_at < timezone.now() - MOVE_LIFE:
        return True
    began, status = dodo.last_payment(subscription.provider_id)
    # A minute less, in case our clock is ahead of theirs.
    ours = began and parse_datetime(began) > subscription.moving_up_at - timedelta(minutes=1)
    return bool(ours and status in ("failed", "cancelled"))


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


def changeable(user: User, plan: str) -> Subscription:
    """Their subscription, as Dodo has it now, if it can move to this plan."""
    subscription = user.subscriptions.filter(status=Subscription.Status.ACTIVE).first()
    if not subscription or plan not in products():
        raise CannotChange("There is no plan to change.")
    sync(user, subscription.provider_id)
    subscription.refresh_from_db()
    if subscription.status != Subscription.Status.ACTIVE:
        raise CannotChange("Your plan isn't active. Update your card first.")
    if subscription.cancels:
        raise CannotChange("You cancelled this plan. Take that back under Manage or cancel, then change it.")
    return subscription


def change_cost(user: User, plan: str) -> tuple[int, str]:
    subscription = changeable(user, plan)
    if plan != User.Plan.PRO or subscription.plan == plan:
        raise CannotChange("Only moving up to Pro costs something now.")
    return dodo.change_cost(subscription.provider_id, products()[plan])


def change_plan(user: User, plan: str) -> None:
    subscription = changeable(user, plan)
    if subscription.moving_up_at:
        raise CannotChange("Your payment for Pro is still on its way. Pro starts by itself once it's through.")
    if subscription.plan == plan:
        # They have it. All there may be to do is to take a downgrade back.
        if not subscription.next_plan:
            raise CannotChange("You already have this plan. Reload this page to see it.")
        dodo.keep_plan(subscription.provider_id)
    elif subscription.next_plan != plan:
        up = plan == User.Plan.PRO
        if up:
            # Before we ask, so that it's known even if Dodo's answer gets lost.
            Subscription.objects.filter(pk=subscription.pk).update(moving_up_at=timezone.now())
        try:
            dodo.change_plan(subscription.provider_id, products()[plan], now=up)
        except dodo.DodoRefused:
            Subscription.objects.filter(pk=subscription.pk).update(moving_up_at=None)
            raise
    # Dodo answers before the card is charged. The job keeps asking, so they may close the page.
    sync(user, subscription.provider_id)
