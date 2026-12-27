"""Reads a subreddit's newest posts through an Apify actor, which we pay about $2 per 1,000 posts.

Customers are never told which service this is: nothing here may reach them except ReadError's sentence.
"""

import logging
import time
from decimal import Decimal

import httpx
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.accounts import keys
from config import web

log = logging.getLogger(__name__)
URL = "https://api.apify.com/v2/"
ACTOR = "clearpath~reddit-subreddit-posts-scraper"
FINISHED = {"SUCCEEDED", "FAILED", "TIMED-OUT", "ABORTED"}
GIVE_UP_AFTER = 180
POSTS = 17
MAX_AGE_HOURS = 72
# The most one read may cost.
MAX_CHARGE_USD = "0.05"
# Two customers in the same subreddit pay once.
KEEP_FOR = 60 * 60 * 6
GONE = {
    "not_found": "This subreddit doesn't exist.",
    "invalid_name": "This subreddit doesn't exist.",
    "banned": "Reddit has banned this subreddit.",
    "private": "This subreddit is private.",
    "quarantined": "Reddit has restricted this subreddit.",
}


class ReadError(Exception):
    """A sentence the page can show. `gone`: trying again won't help."""

    def __init__(self, text: str, gone: bool = False):
        super().__init__(text)
        self.gone = gone


def available() -> bool:
    return bool(settings.APIFY_API_KEY)


def read(name: str, key: str = "") -> tuple[list[dict], Decimal]:
    """The subreddit's newest posts, and what they cost us: nothing with their own `key`."""
    kept = f"subreddit:{name.lower()}"
    if (posts := cache.get(kept)) is not None:
        return posts, Decimal(0)
    day = f"subreddit-reads:{timezone.now():%Y-%m-%d}"
    cache.add(day, 0, 60 * 60 * 25)
    if not key and cache.incr(day) > settings.SUBREDDIT_READS_PER_DAY:
        raise ReadError("We've read enough of Reddit for today. Try again tomorrow.")
    try:
        keys.count(key)
        rows, cost = run(name, key)
    except keys.LimitReached as reached:
        raise ReadError(str(reached)) from None
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        log.warning("Reading r/%s failed: %s", name, type(error).__name__)
        refused = key and isinstance(error, httpx.HTTPStatusError) and error.response.status_code in (401, 402, 403)
        if refused:
            raise ReadError("Apify refused your key, or it has no credit left. Check it in Settings.") from None
        raise ReadError("We couldn't read this subreddit just now.") from None
    if key:
        cost = Decimal(0)
    for row in rows:
        if row.get("_type") == "subreddit" and row.get("_status") in GONE:
            raise ReadError(GONE[row["_status"]], gone=True)
    posts = [post for post in map(post_fields, rows) if post]
    cache.set(kept, posts, KEEP_FOR)
    return posts, cost


def run(name: str, key: str = "") -> tuple[list[dict], Decimal]:
    body = {
        "subreddit": name,
        "sort": "new",
        "timeFilter": "week",
        "maxPostsPerSubreddit": POSTS,
        "maxAgeHours": MAX_AGE_HOURS,
        "includeComments": False,
    }
    with web.client(timeout=90) as http:
        http.headers["Authorization"] = f"Bearer {key or settings.APIFY_API_KEY}"

        def answer(response: httpx.Response):
            response.raise_for_status()
            return response.json()

        limits = {"waitForFinish": 60, "maxTotalChargeUsd": MAX_CHARGE_USD}
        job = answer(http.post(f"{URL}acts/{ACTOR}/runs", params=limits, json=body))["data"]
        end = time.monotonic() + GIVE_UP_AFTER
        while job["status"] not in FINISHED and time.monotonic() < end:
            job = answer(http.get(f"{URL}actor-runs/{job['id']}", params={"waitForFinish": 60}))["data"]
        if job["status"] != "SUCCEEDED":
            raise ValueError(job["status"])
        rows = answer(http.get(f"{URL}datasets/{job['defaultDatasetId']}/items", params={"clean": "true"}))
    return rows, Decimal(str(job.get("usageTotalUsd") or 0))


def post_fields(row: dict) -> dict | None:
    """None for what can't be answered: moderators' notices, locked and adult posts."""
    if row.get("_type", "post") != "post" or not row.get("id") or not row.get("title"):
        return None
    if any(row.get(flag) for flag in ("stickied", "pinned", "locked", "over_18")):
        return None
    link = row.get("permalink") or ""
    if not link.startswith("/r/"):
        return None
    return {
        "reddit_id": str(row["id"])[:20],
        "title": row["title"][:300],
        "body": (row.get("selftext") or "")[:4000],
        "url": f"https://www.reddit.com{link}"[:500],
        "score": int(row.get("score") or 0),
        "comments": int(row.get("num_comments") or 0),
        "posted": float(row.get("created_utc") or 0),
    }
