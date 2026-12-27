"""The YouTube Data API. A key gets 10,000 free calls a day, of which 100 may be searches."""

import logging
import re
from datetime import datetime

import httpx

from apps.accounts import keys
from config import web

log = logging.getLogger(__name__)
URL = "https://www.googleapis.com/youtube/v3/"
CHANNEL_ID = re.compile(r"(?:^|/channel/)(UC[\w-]{22})(?:[/?#]|$)")
VIDEO = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/live/)([\w-]{11})")
HANDLE = re.compile(r"(?:^|youtube\.com/)@([\w.-]+)")
# YouTube keeps a list of each channel's long videos and one of its Shorts, beside the list of all uploads.
LONG, SHORT = "UULF", "UUSH"


class YouTubeError(Exception):
    """Says what the person can do about it."""


class UsedUp(YouTubeError):
    """Nothing is wrong with the topic: the month's searches are gone."""


class YouTube:
    def __init__(self, key: str, before_call=lambda: None):
        self.key, self.before_call = key, before_call

    def get(self, path: str, **params) -> dict:
        """What YouTube says. {} when it doesn't exist, which for a list means it's empty."""
        self.before_call()
        try:
            keys.count(self.key)
        except keys.LimitReached as reached:
            raise UsedUp(str(reached)) from None
        try:
            with web.client(timeout=20) as http:
                response = http.get(URL + path, params=params, headers={"X-Goog-Api-Key": self.key})
            if response.status_code == 404:
                return {}
            body = response.json()
        except (httpx.HTTPError, ValueError):
            raise YouTubeError("YouTube didn't answer. Try again in a minute.") from None
        if response.status_code == 200:
            return body
        errors = (body.get("error") or {}).get("errors") or [{}]
        if errors[0].get("reason") in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
            raise YouTubeError("We've searched YouTube enough for today. Try again tomorrow.")
        log.error("YouTube refused: %s", errors[0].get("reason") or response.status_code)
        raise YouTubeError("YouTube isn't answering us right now. Try again later.")

    def find(self, text: str) -> dict:
        """The channel behind what they pasted: a link to it or to one of its videos, or its @handle."""
        text = text.strip()
        look = None
        if match := CHANNEL_ID.search(text):
            look = {"id": match[1]}
        elif match := VIDEO.search(text):
            videos = self.get("videos", part="snippet", id=match[1]).get("items")
            look = {"id": videos[0]["snippet"]["channelId"]} if videos else None
        elif match := HANDLE.search(text) or re.fullmatch(r"([\w.-]+)", text):
            look = {"forHandle": f"@{match[1]}"}
        found = self.get("channels", part="snippet,statistics", **look).get("items") if look else None
        if not found:
            raise YouTubeError("We couldn't find that channel. Paste its link, such as youtube.com/@name.")
        return found[0]

    def videos(self, ids: list[str]) -> list[dict]:
        if not ids:
            return []
        rows = self.get("videos", part="snippet,statistics,contentDetails", id=",".join(ids)).get("items", [])
        return [video_fields(row) for row in rows if "viewCount" in row.get("statistics", {})]

    def latest(self, channel_id: str, short: bool) -> list[dict]:
        """A channel's 50 latest Shorts, or its 50 latest long videos. Live streams are in neither."""
        page = self.get(
            "playlistItems",
            part="contentDetails",
            playlistId=(SHORT if short else LONG) + channel_id[2:],
            maxResults=50,
        )
        found = self.videos([row["contentDetails"]["videoId"] for row in page.get("items", [])])
        return [{**video, "is_short": short} for video in found]

    def search(self, words: str, since: datetime) -> list[dict]:
        """The 50 videos YouTube finds most relevant. One of the day's 100 searches."""
        page = self.get(
            "search", part="id", type="video", q=words, maxResults=50, publishedAfter=f"{since:%Y-%m-%dT%H:%M:%SZ}"
        )
        return self.videos([row["id"]["videoId"] for row in page.get("items", [])])

    def channels(self, ids: list[str]) -> list[dict]:
        rows = self.get("channels", part="snippet,statistics", id=",".join(ids), maxResults=50) if ids else {}
        return rows.get("items", [])


def picture(thumbnails: dict) -> str:
    return next((thumbnails[size]["url"] for size in ("medium", "high", "default") if size in thumbnails), "")


def video_fields(row: dict) -> dict:
    about = row["snippet"]
    return {
        "youtube_id": row["id"],
        "channel_id": about.get("channelId", ""),
        "title": about["title"][:300],
        "thumbnail_url": picture(about.get("thumbnails", {})),
        "published_at": datetime.fromisoformat(about["publishedAt"]),
        # A Short is at most 3 minutes. Whether this one is shows in the list its channel has it in.
        "is_short": bool(re.fullmatch(r"PT([12]M)?(\d+S)?|PT3M", row.get("contentDetails", {}).get("duration", ""))),
        "views": int(row["statistics"]["viewCount"]),
    }


def channel_fields(row: dict) -> dict:
    about, numbers = row["snippet"], row.get("statistics", {})
    hidden = numbers.get("hiddenSubscriberCount") or "subscriberCount" not in numbers
    return {
        "title": about["title"][:200],
        "handle": about.get("customUrl", "")[:100],
        "avatar_url": picture(about.get("thumbnails", {})),
        "subscribers": None if hidden else int(numbers["subscriberCount"]),
    }
