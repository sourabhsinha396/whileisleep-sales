"""The X API, with our bearer token or someone's own. X takes $0.005 per post and $0.01 per profile."""

import logging
import re
from datetime import datetime
from html import unescape

import httpx

from apps.accounts import keys
from config import web

log = logging.getLogger(__name__)
URL = "https://api.x.com/2/"
HANDLE = re.compile(r"(?:(?:x|twitter)\.com/|^@?)(\w{1,15})(?:[/?#]|$)", re.IGNORECASE)
NOT_PEOPLE = {"home", "i", "search", "explore", "intent", "share", "hashtag", "settings", "messages"}
# The fewest likes a post on a topic needs, so that we don't pay to read what nobody liked.
MIN_LIKES = 10
POST_FIELDS = "public_metrics,created_at,note_tweet,entities"
USER_FIELDS = "public_metrics,profile_image_url"


class XError(Exception):
    """Says what the person can do about it."""


class UsedUp(XError):
    """Nothing is wrong with the search: the month's are gone."""


class X:
    def __init__(self, key: str):
        self.key = key

    def get(self, path: str, **params) -> dict:
        try:
            keys.count(self.key)
        except keys.LimitReached as reached:
            raise UsedUp(str(reached)) from None
        try:
            with web.client(timeout=20) as http:
                response = http.get(URL + path, params=params, headers={"Authorization": f"Bearer {self.key}"})
            body = response.json()
        except (httpx.HTTPError, ValueError):
            raise XError("X didn't answer. Try again in a minute.") from None
        if response.status_code == 200:
            return body
        if response.status_code == 400:
            raise XError("X couldn't search for this. Try other words.")
        # No credits, a limit reached or a bad token. Ours to fix, so they only hear that it doesn't work.
        log.error("X answered %s: %s", response.status_code, body.get("type") or body.get("title"))
        raise XError("X isn't available right now. Try again later.")

    def find(self, text: str) -> dict:
        match = HANDLE.search(text.strip())
        if not match or match[1].lower() in NOT_PEOPLE:
            raise XError("Paste a link such as x.com/name, or type @name.")
        found = self.get(f"users/by/username/{match[1]}", **{"user.fields": USER_FIELDS}).get("data")
        if not found:
            raise XError("We couldn't find that account on X.")
        return author_fields(found)

    def latest(self, user_id: str, count: int) -> list[dict]:
        """What they wrote themselves: no reposts and no replies."""
        params = {"tweet.fields": POST_FIELDS, "max_results": count, "exclude": "retweets,replies"}
        return [post_fields(row) for row in self.get(f"users/{user_id}/tweets", **params).get("data", [])]

    def search(self, words: str, count: int) -> list[dict]:
        """The last week's posts on this that people liked. Without who wrote them, which X may take a cent each for."""
        params = {"tweet.fields": POST_FIELDS, "max_results": count, "sort_order": "relevancy"}
        query = f"{words} -is:retweet -is:reply min_likes:{MIN_LIKES}"
        return [post_fields(row) for row in self.get("tweets/search/recent", query=query, **params).get("data", [])]


def author_fields(row: dict) -> dict:
    return {
        "author_id": row["id"],
        "handle": row["username"],
        "author": row["name"][:200],
        "avatar_url": row.get("profile_image_url", ""),
        "followers": row.get("public_metrics", {}).get("followers_count"),
    }


def full_text(row: dict) -> str:
    """As people see it: long posts whole, real links for X's short ones, and none for the pictures under it."""
    long = row.get("note_tweet") or {}
    text = long.get("text") or row["text"]
    for link in ((long if long.get("text") else row).get("entities") or {}).get("urls", []):
        real = "" if link.get("media_key") else link.get("expanded_url", link["url"])
        text = text.replace(link["url"], real)
    # X writes & as &amp;.
    return unescape(text).strip()


def post_fields(row: dict) -> dict:
    numbers = row.get("public_metrics", {})
    return {
        "x_id": row["id"],
        "text": full_text(row),
        "published_at": datetime.fromisoformat(row["created_at"]),
        "views": numbers.get("impression_count", 0),
        "likes": numbers.get("like_count", 0),
        "replies": numbers.get("reply_count", 0),
    }
