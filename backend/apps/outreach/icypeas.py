"""Icypeas: finds people at companies, and their work email. Its terms want the first email to say where we got their
details, see `rules.source_note`."""

import logging
import time

import httpx
from django.conf import settings

from apps.accounts import keys
from config import web

log = logging.getLogger(__name__)
URL = "https://app.icypeas.com/api"
# It asks for at least 3 seconds between two looks at the same search.
WAIT = 3
LOOKS = 15
RUNNING = {"NONE", "SCHEDULED", "IN_PROGRESS"}
# "probable" may still bounce, so it is checked again before we send to it.
SURE = {"ultra_sure", "very_sure"}


class IcypeasError(Exception):
    """The message is safe to show."""


def available(key: str = "") -> bool:
    return bool(key or settings.ICYPEAS_API_KEY)


def count_one(key: str) -> None:
    try:
        keys.count(key)
    except keys.LimitReached as reached:
        raise IcypeasError(str(reached)) from None


def post(path: str, body: dict, key: str = "") -> dict:
    """With `key` it runs on the person's own account, and otherwise on ours."""
    try:
        with web.client(timeout=40) as http:
            response = http.post(f"{URL}/{path}", json=body, headers={"Authorization": key or settings.ICYPEAS_API_KEY})
        data = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise IcypeasError("Our people search didn't answer. Try again in a minute.") from error
    if response.status_code >= 400 or not isinstance(data, dict) or not data.get("success"):
        if key:
            raise IcypeasError("Icypeas refused your key, or it has no credits left. Check it in Settings, under Keys.")
        # Out of credits and a wrong key look the same to a customer, but not to us.
        log.error("Icypeas %s: %s %s", path, response.status_code, str(data)[:300])
        raise IcypeasError("Our people search isn't working right now. Try again later.")
    return data


def count(query: dict, key: str = "") -> int:
    """Free."""
    return int(post("find-people/count", {"query": query}, key).get("total") or 0)


def people(query: dict, size: int, key: str = "") -> list[dict]:
    count_one(key)
    rows = post("find-people", {"query": query, "pagination": {"size": size}}, key).get("leads")
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def email_of(first: str, last: str, domain: str, looks: int = LOOKS, key: str = "") -> tuple[str, bool]:
    """Their address, and whether it surely exists. ('', False) when it can't be found, which is free."""
    count_one(key)
    item = (
        post("email-search", {"firstname": first, "lastname": last, "domainOrCompany": domain}, key).get("item") or {}
    )
    for _ in range(looks):
        time.sleep(WAIT)
        rows = post("bulk-single-searchs/read", {"id": item.get("_id")}, key).get("items") or [{}]
        if rows[0].get("status") in RUNNING:
            continue
        emails = (rows[0].get("results") or {}).get("emails") or [{}]
        return (emails[0].get("email") or "").lower(), emails[0].get("certainty") in SURE
    raise IcypeasError("The search for their address took too long. Try again.")
