"""One balance of credits a month for the paid plan, over all of an account's products. People spend it on whatever they
like: emails, Reddit, X or YouTube. Together they can't cost us more than 40% of the price."""

from datetime import date

from django.conf import settings
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from ninja import Schema

from . import keys
from .models import Usage, User

Kind = Usage.Kind
# Whose key each kind of credit pays for.
SERVICE = {Kind.EMAILS: keys.S.ICYPEAS, Kind.REDDIT: keys.S.APIFY, Kind.X: keys.S.X, Kind.YOUTUBE: keys.S.YOUTUBE}


def on_their_key(user: User, kind: str, service: str = "") -> bool:
    return keys.covers(user, service or SERVICE[kind])


class UsageOut(Schema):
    used: int
    limit: int


def this_month() -> date:
    return timezone.now().date().replace(day=1)


def next_month() -> date:
    month = this_month()
    return date(month.year + month.month // 12, month.month % 12 + 1, 1)


def price(what: str) -> int:
    return settings.CREDITS[what]


def limit(user: User) -> int:
    """The free plan gets a few emails, once."""
    if user.is_pro:
        return settings.PRO_CREDITS_PER_MONTH
    return settings.CREDITS_PER_MONTH if user.paid else settings.FREE_EMAILS * price("email")


def a_day(user: User, most: int) -> int:
    """How much of something this account may do in a day."""
    return most * settings.PRO_TIMES_A_DAY if user.is_pro else most


def used(user: User) -> int:
    rows = user.usage.filter(month=this_month()) if user.paid else user.usage.all()
    return rows.aggregate(all=Sum("used"))["all"] or 0


def left(user: User) -> int:
    return max(0, limit(user) - used(user))


def enough(user: User, kind: str, amount: int, service: str = "") -> bool:
    return on_their_key(user, kind, service) or left(user) >= amount


def spend(user: User, kind: str, amount: int, service: str = "") -> bool:
    """False when there isn't enough left. Two at once can't both take the last ones. Nothing is taken for what runs on
    their own key. `service` when it isn't the kind's usual one."""
    if on_their_key(user, kind, service):
        return True
    with transaction.atomic():
        User.objects.select_for_update().get(pk=user.pk)
        if left(user) < amount:
            return False
        row, _ = Usage.objects.get_or_create(user=user, kind=kind, month=this_month())
        Usage.objects.filter(pk=row.pk).update(used=F("used") + amount)
    return True


def give_back(user: User, kind: str, amount: int, service: str = "") -> None:
    if on_their_key(user, kind, service):
        return
    Usage.objects.filter(user=user, kind=kind, month=this_month(), used__gte=amount).update(used=F("used") - amount)


def shown(user: User) -> dict | None:
    """None on the free plan."""
    return {"used": used(user), "limit": limit(user), "left": left(user)} if user.paid else None


def report(user: User) -> dict:
    """What the credits went on this month, and how many they used in earlier ones."""
    now = dict(user.usage.filter(month=this_month()).values_list("kind", "used"))
    earlier = user.usage.filter(month__lt=this_month()).values("month").annotate(all=Sum("used")).order_by("-month")
    return {
        "paid": user.paid,
        # Someone who left the paid plan has used far more than the free one gives.
        "used": min(used(user), limit(user)),
        "limit": limit(user),
        "resets_on": next_month() if user.paid else None,
        "kinds": [{"kind": kind, "used": now.get(kind, 0)} for kind in Kind.values],
        "earlier": [{"month": row["month"], "used": row["all"]} for row in earlier[:12] if row["all"]],
        "prices": settings.CREDITS,
    }


def for_agent(user: User) -> dict:
    """What an agent needs to decide whether a lookup is worth it."""
    theirs = [kind for kind in SERVICE if on_their_key(user, kind)]
    return {
        "plan": "paid" if user.paid else "free",
        "credits_left": left(user),
        "credits_used": min(used(user), limit(user)),
        "credits_in_all": limit(user),
        "new_credits_on": next_month() if user.paid else None,
        "takes": settings.CREDITS,
        # These run on the person's own keys: we count nothing, so there is no reason to hold back.
        "takes_nothing": theirs,
    }


def too_few(user: User, amount: int) -> str:
    """Why they can't do something that takes this many."""
    if not user.paid:
        return (
            f"You've used your {settings.FREE_EMAILS} free emails. The paid plans start at "
            f"{settings.CREDITS_PER_MONTH} credits a month. You can upgrade in Settings."
        )
    following = f"{next_month():%B} 1"
    if rest := left(user):
        return f"This takes {amount} credits, and you have {rest} left. You get new ones on {following}."
    return f"You've used all {limit(user)} credits for this month. You get new ones on {following}."
