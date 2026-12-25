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
    # Whether it can be bought here.
    available: bool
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
        "available": services.available(),
        "status": subscription.status if subscription else "",
        "next_billing_at": subscription.next_billing_at if subscription else None,
        "cancels": bool(subscription and subscription.cancels),
    }


@api.get("/usage", response=ReportOut)
def report(request):
    return usage.report(request.user)


@api.post("/workspaces/{key}/plan/checkout", response=LinkOut)
def checkout(request, key: str):
    """Where they pay."""
    back = site(request, key)
    if not services.available():
        raise HttpError(400, "The paid plan isn't on sale yet.")
    try:
        return {"url": services.checkout_url(request.user, back)}
    except services.AlreadyPaid:
        raise HttpError(400, "You already have a paid plan. Reload this page to see it.") from None
    except dodo.DodoError as error:
        raise unavailable(error) from error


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
