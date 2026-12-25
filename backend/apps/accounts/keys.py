"""People's own keys for the services we use. Someone who brings a key pays that service themselves, so it takes none
of their credits, and it also works on the free plan."""

from django.conf import settings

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
# We choose and write with AI for these. On the free plan that has to run on their key too.
WITH_AI = {S.YOUTUBE, S.APIFY, S.X}


def own(user: User | None, service: str) -> str:
    """Their key. '' when they have none."""
    if user is None:
        return ""
    if not hasattr(user, "_own_keys"):
        user._own_keys = {key.service: key.value for key in user.api_keys.all()}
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
