"""People's own keys for the services we use. Someone who brings a key pays that service themselves, so it takes none
of their credits, and it also works on the free plan."""

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .models import ApiKey, User

S = ApiKey.Service
OURS = {
    S.ICYPEAS: "ICYPEAS_API_KEY",
    S.REOON: "REOON_API_KEY",
    S.YOUTUBE: "YOUTUBE_API_KEY",
    S.APIFY: "APIFY_API_KEY",
    S.X: "X_BEARER_TOKEN",
    S.OPENROUTER: "OPENROUTER_API_KEY",
}
# The most requests a day with someone's own key, until they choose a number themselves. Asking whether a key works or
# an answer is ready isn't counted. One topic on YouTube takes about 30 requests, which are free, so it starts higher.
REQUESTS_PER_DAY = dict.fromkeys(S, 20) | {S.YOUTUBE: 2000}
# We choose and write with AI for these. On the free plan that has to run on their key too.
WITH_AI = {S.YOUTUBE, S.APIFY, S.X}


class LimitReached(Exception):
    """The message is safe to show."""


class OwnKey(str):
    """Someone's own key. It carries its limit, so that whoever calls the service can count without the user."""

    def __new__(cls, key: ApiKey):
        self = super().__new__(cls, key.value)
        self.service, self.limit = key.service, limit_of(key)
        self.counter = counter(key.user_id, key.service)
        return self


def limit_of(key: ApiKey) -> int:
    return key.daily_limit or REQUESTS_PER_DAY[key.service]


def counter(user_id: int, service: str) -> str:
    return f"own-key:{user_id}:{service}"


def today(name: str) -> str:
    return f"{name}:{timezone.now():%Y-%m-%d}"


def used_today(key: ApiKey) -> int:
    # The ones we refused were counted too.
    return min(cache.get(today(counter(key.user_id, key.service)), 0), limit_of(key))


def count(key: str) -> None:
    """Call it before each request. Only someone's own key has a limit here: ours have theirs elsewhere."""
    if not isinstance(key, OwnKey):
        return
    day = today(key.counter)
    cache.add(day, 0, 60 * 60 * 25)
    if cache.incr(day) > key.limit:
        name = S(key.service).label
        raise LimitReached(
            f"We've made {key.limit} requests with your {name} key today, which is your limit. Raise it in Settings, "
            "under Keys, or try again tomorrow."
        )


def own(user: User | None, service: str) -> str:
    """Their key. '' when they have none."""
    if user is None:
        return ""
    if not hasattr(user, "_own_keys"):
        user._own_keys = {key.service: OwnKey(key) for key in user.api_keys.all()}
    return user._own_keys.get(service, "")


def forget(user: User) -> None:
    """After a key was saved or removed."""
    user.__dict__.pop("_own_keys", None)


def using(user: User | None, service: str) -> str:
    """Their key, when everything this service needs runs on their keys. '' when it runs on ours."""
    return own(user, service) if user is not None and covers(user, service) else ""


def key_for(user: User | None, service: str) -> str:
    """Theirs, or else ours."""
    return using(user, service) or getattr(settings, OURS[service])


def covers(user: User, service: str, ai: bool | None = None) -> bool:
    """Whether what they do with this service runs on their own keys, so that it costs us nothing."""
    needs_ai = service in WITH_AI if ai is None else ai
    if not own(user, service):
        return False
    return user.paid or not needs_ai or bool(own(user, S.OPENROUTER))


def full(user: User, service: str, ai: bool | None = None) -> bool:
    """Whether they get what the paid plan gets from this service."""
    return user.paid or covers(user, service, ai)


def missing(user: User, service: str) -> str:
    """What a free account still has to add before its own key for this works."""
    if own(user, service) and not covers(user, service):
        return " Add your OpenRouter key in Settings too: we choose and write with AI."
    return ""
