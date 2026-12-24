import logging
from datetime import date, datetime
from typing import Literal

from django.conf import settings
from ninja import Router, Schema
from ninja.errors import HttpError

from apps.accounts import usage
from apps.accounts.models import User
from apps.workspaces.apis import get_workspace

from . import dodo, services

log = logging.getLogger(__name__)
api = Router(tags=["billing"])


class PlanOut(Schema):
    paid: bool
    # Which one, while they pay.
    plan: User.Plan
    # The one it changes to at the next payment, or empty.
    next_plan: User.Plan | Literal[""]
    # Waiting for the payment that turns Pro on.
    moving_up: bool
    # Whether anything can be bought here, and which plans.
    available: bool
    on_sale: list[User.Plan]
    # Empty for an account that never paid, or that we set to paid by hand.
    status: str
    next_billing_at: datetime | None
    cancels: bool


class KindOut(Schema):
    kind: usage.Kind
    used: int


class MonthOut(Schema):
    month: date
    used: int


class ReportOut(usage.UsageOut):
    paid: bool
    # None on the free plan, whose credits come once.
    resets_on: date | None
    kinds: list[KindOut]
    earlier: list[MonthOut]
    # What each thing takes.
    prices: dict[str, int]


class LinkOut(Schema):
    url: str


class PlanIn(Schema):
    plan: User.Plan = User.Plan.STARTER


class CostOut(Schema):
    cents: int
    currency: str


def unavailable(error: dodo.DodoError) -> HttpError:
    log.warning("Dodo: %s", error)
    return HttpError(502, "The payment service didn't answer. Try again in a minute.")


def site(request, key: str) -> str:
    return f"{settings.SITE_URL}/w/{get_workspace(request, key).key}"


@api.post("/plan/refresh", response=PlanOut)
def refresh(request):
    """The plan as it is at Dodo now. The page they return to after paying asks this until it says paid."""
    services.refresh(request.user)
    return state(request.user)


def state(user: User) -> dict:
    user.refresh_from_db()
    subscription = services.current(user)
    return {
        "paid": user.paid,
        "plan": user.plan,
        "next_plan": subscription.next_plan if subscription and user.paid else "",
        "moving_up": bool(subscription and subscription.moving_up_at),
        "available": services.available(),
        "on_sale": list(services.products()),
        "status": subscription.status if subscription else "",
        "next_billing_at": subscription.next_billing_at if subscription else None,
        "cancels": bool(subscription and subscription.cancels),
    }


@api.get("/usage", response=ReportOut)
def report(request):
    return usage.report(request.user)


@api.post("/workspaces/{key}/plan/checkout", response=LinkOut)
def checkout(request, key: str, data: PlanIn = PlanIn()):  # noqa: B008
    """Where they pay."""
    back = site(request, key)
    if data.plan not in services.products():
        raise HttpError(400, "This plan isn't on sale yet.")
    try:
        return {"url": services.checkout_url(request.user, back, data.plan)}
    except services.AlreadyPaid:
        raise HttpError(400, "You already have a paid plan. Reload this page to see it.") from None
    except dodo.DodoError as error:
        raise unavailable(error) from error


@api.post("/plan/cost", response=CostOut)
def cost(request, data: PlanIn):
    """What moving up would take from their card today."""
    try:
        cents, currency = services.change_cost(request.user, data.plan)
    except services.CannotChange as error:
        raise HttpError(400, str(error)) from None
    except dodo.DodoError as error:
        raise unavailable(error) from error
    return {"cents": cents, "currency": currency}


@api.post("/plan/change", response=PlanOut)
def change(request, data: PlanIn):
    """Moves up now, or down at the next payment."""
    try:
        services.change_plan(request.user, data.plan)
    except services.CannotChange as error:
        raise HttpError(400, str(error)) from None
    except dodo.DodoError as error:
        raise unavailable(error) from error
    return state(request.user)


@api.post("/workspaces/{key}/plan/manage", response=LinkOut)
def manage(request, key: str, tab: Literal["plan", "billing"] = "plan"):
    """Where they change their card, read invoices or cancel."""
    back = site(request, key)
    subscription = services.current(request.user)
    if not subscription or not services.available():
        raise HttpError(400, "There is no plan to manage yet.")
    try:
        return {"url": dodo.portal_link(subscription.customer_id, f"{back}/settings?tab={tab}")}
    except dodo.DodoError as error:
        raise unavailable(error) from error
