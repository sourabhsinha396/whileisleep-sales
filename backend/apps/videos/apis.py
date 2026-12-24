from typing import Literal

from django.core.cache import cache
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError
from pydantic import Field

from apps.accounts import keys, usage
from apps.outreach.models import Outcome
from apps.workspaces.apis import get_workspace

from . import services
from .models import Channel, Idea, Video
from .tasks import find_new, finding, refresh_if_old, refreshing

api = Router(tags=["videos"])
PAGE = 200
LINK = r"^(https?://\S+)?$"


class TopicOut(Schema):
    id: int
    text: str
    problem: str
    outliers: int


class ChannelOut(Schema):
    id: int
    title: str
    handle: str
    url: str
    avatar_url: str
    subscribers: int | None
    problem: str
    outliers: int


class VideoOut(Schema):
    id: int
    title: str
    url: str
    thumbnail_url: str
    channel: str
    channel_id: int
    topic_id: int | None
    is_short: bool
    published_at: str
    views: int
    usual_views: int
    times_usual: float
    why: str


class IdeaOut(Schema):
    id: int
    title: str
    hook: str
    outline: str
    why: str
    status: Idea.Status
    link: str
    videos: list[VideoOut]


class PageOut(Schema):
    # Only the paid plan finds more.
    paid: bool
    month: usage.UsageOut | None
    # Whether we're still finding a new account's first videos.
    finding: bool
    # Whether we're looking for more, and why the last look didn't work.
    refreshing: bool
    note: str
    suggested_topics: list[str]
    topics: list[TopicOut]
    channels: list[ChannelOut]
    videos: list[VideoOut]
    ideas: list[IdeaOut]


class TopicIn(Schema):
    topic: str = Field(min_length=3, max_length=100, description="Words a buyer would type into YouTube")


class ChannelIn(Schema):
    channel: str = Field(min_length=2, max_length=300)


class IdeaFields(Schema):
    title: str = Field(min_length=1, max_length=100, description="The video's title, as it would be published")
    hook: str = Field("", max_length=500, description="What is said or shown in the first 10 seconds")
    outline: str = Field("", max_length=3000, description="The parts of the video, one per line")
    why: str = Field("", max_length=500, description="Why it could work for this product's buyers")


class IdeaIn(IdeaFields):
    videos: list[int] = Field([], max_length=5)


class MoveIn(Schema):
    status: Idea.Status
    reason: Outcome.Reason | Literal[""] = ""
    link: str = Field("", max_length=500, pattern=LINK)


def channel_out(channel: Channel, count: int) -> dict:
    return {
        **{f: getattr(channel, f) for f in ("id", "title", "handle", "avatar_url", "subscribers", "problem")},
        "url": f"https://www.youtube.com/channel/{channel.youtube_id}",
        "outliers": count,
    }


def video_out(video: Video) -> dict:
    fields = ("id", "title", "thumbnail_url", "is_short", "views", "channel_id", "topic_id", "why")
    path = "shorts/" if video.is_short else "watch?v="
    return {
        **{f: getattr(video, f) for f in fields},
        "url": f"https://www.youtube.com/{path}{video.youtube_id}",
        "channel": video.channel.title,
        "published_at": video.published_at.isoformat(),
        # An idea may come from a video that has since gone back to usual.
        "usual_views": video.usual_views or 0,
        "times_usual": video.times_usual or 0,
    }


def idea_out(idea: Idea) -> dict:
    fields = ("id", "title", "hook", "outline", "why", "status", "link")
    return {**{f: getattr(idea, f) for f in fields}, "videos": [video_out(v) for v in idea.videos.all()]}


@api.get("/workspaces/{key}/youtube", response=PageOut)
def page(request, key: str):
    workspace = get_workspace(request, key)
    refresh_if_old(workspace)
    stands_out = Q(
        videos__times_usual__gte=services.STANDS_OUT, videos__views__gte=services.MIN_VIEWS, videos__hidden=False
    )
    channels = workspace.channels.filter(watched=True).annotate(count=Count("videos", filter=stands_out))
    ideas = workspace.ideas.exclude(status=Idea.Status.SKIPPED).prefetch_related("videos__channel")
    return {
        # Whether they can find more: on a paid plan, or with their own keys.
        "paid": keys.full(workspace.owner, keys.S.YOUTUBE),
        "month": usage.shown(workspace.owner),
        "finding": finding(workspace),
        "refreshing": refreshing(workspace),
        "note": cache.get(f"refresh-note:{workspace.pk}") or "",
        "suggested_topics": services.suggested_topics(workspace),
        "topics": workspace.topics.annotate(outliers=Count("videos", filter=stands_out)),
        "channels": [channel_out(c, c.count) for c in channels],
        "videos": [video_out(v) for v in services.outliers(workspace)[:PAGE]],
        "ideas": [idea_out(i) for i in ideas[:PAGE]],
    }


@api.post("/workspaces/{key}/youtube/refresh")
def refresh(request, key: str):
    find_new(get_workspace(request, key))
    return {"ok": True}


@api.post("/workspaces/{key}/youtube/topics")
def add_topic(request, key: str, data: TopicIn):
    """Searches at once, which takes a few seconds."""
    topic = services.add_topic(get_workspace(request, key), data.topic)
    return {"id": topic.id, "outliers": topic.videos.count()}


@api.delete("/workspaces/{key}/youtube/topics/{topic_id}")
def remove_topic(request, key: str, topic_id: int):
    get_object_or_404(get_workspace(request, key).topics, pk=topic_id).delete()
    return {"ok": True}


@api.post("/workspaces/{key}/youtube/channels")
def add_channel(request, key: str, data: ChannelIn):
    channel = services.add_channel(get_workspace(request, key), data.channel)
    return {"id": channel.id, "title": channel.title}


@api.delete("/workspaces/{key}/youtube/channels/{channel_id}")
def remove_channel(request, key: str, channel_id: int):
    get_object_or_404(get_workspace(request, key).channels, pk=channel_id).delete()
    return {"ok": True}


@api.post("/workspaces/{key}/youtube/ideas", response=IdeaOut)
def add_idea(request, key: str, data: IdeaIn):
    fields = data.dict()
    if not fields["title"].strip():
        raise HttpError(400, "Give it a title.")
    return idea_out(services.add_idea(get_workspace(request, key), fields.pop("videos"), **fields))


@api.post("/workspaces/{key}/youtube/ideas/{idea_id}", response=IdeaOut)
def move_idea(request, key: str, idea_id: int, data: MoveIn):
    return idea_out(services.move_idea(get_workspace(request, key), idea_id, data.status, data.reason, data.link))
