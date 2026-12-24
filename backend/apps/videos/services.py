"""What people, and their agents, can do with channels and video ideas."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from statistics import median

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.accounts.models import User
from apps.workspaces.models import Workspace
from apps.workspaces.reading import about, clean
from config import ai

from .models import Channel, Idea, Topic, Video
from .youtube import UsedUp, YouTube, YouTubeError, channel_fields

MAX_CHANNELS = 20
MAX_TOPICS = 10
MAX_IDEAS = 50
# A video stands out from this many times its channel's usual views. A small channel's lucky 60 views don't count.
STANDS_OUT = 3
MIN_VIEWS = 1000
# Newer videos are still collecting views, so they don't say what is usual.
SETTLED = timedelta(days=7)
MIN_HISTORY = 5
# How far back a search looks, and how many of the videos it finds are checked against their channel.
LOOK_BACK = timedelta(days=365)
CHECKED = 15


def youtube_for(user: User) -> YouTube:
    if own := keys.using(user, keys.S.YOUTUBE):
        return YouTube(own)
    if not user.paid:
        raise HttpError(
            400,
            "Finding more videos is part of the paid plan, or free with your own Google Cloud and OpenRouter keys. "
            f"Both are in Settings.{keys.missing(user, keys.S.YOUTUBE)}",
        )
    if not settings.YOUTUBE_API_KEY:
        raise HttpError(400, "We can't search YouTube right now. Try again later.")
    return our_youtube(user)


class OurYouTube(YouTube):
    """With our key, whose 100 searches a day all customers share. Counts each against `user`'s month."""

    def __init__(self, before_call, user: User | None):
        super().__init__(settings.YOUTUBE_API_KEY, before_call)
        self.user = user

    def search(self, words, since):
        if self.user and not usage.spend(self.user, usage.Kind.YOUTUBE, usage.price("youtube")):
            raise UsedUp(usage.too_few(self.user, usage.price("youtube")))
        try:
            return super().search(words, since)
        except YouTubeError:
            if self.user:
                usage.give_back(self.user, usage.Kind.YOUTUBE, usage.price("youtube"))
            raise


def our_youtube(user: User | None = None) -> YouTube:
    def count_ours():
        day = f"youtube-calls:{timezone.now():%Y-%m-%d}"
        cache.add(day, 0, 60 * 60 * 25)
        if cache.incr(day) > settings.YOUTUBE_CALLS_PER_DAY:
            raise YouTubeError("We've read enough channels for today. Try again tomorrow.")

    return OurYouTube(count_ours, user)


def compare(video: dict, others: list[dict], now) -> dict:
    """Sets a video against its channel's others of the same length."""
    views = [
        v["views"] for v in others if v["youtube_id"] != video["youtube_id"] and v["published_at"] <= now - SETTLED
    ]
    usual = int(median(views)) if len(views) >= MIN_HISTORY else None
    return {**video, "usual_views": usual, "times_usual": round(video["views"] / usual, 2) if usual else None}


def stands_out(video: dict) -> bool:
    return video["views"] >= MIN_VIEWS and (video["times_usual"] or 0) >= STANDS_OUT


def save_videos(channel: Channel, videos: list[dict], now, **extra) -> None:
    names = [f for f in videos[0] if f not in ("youtube_id", "channel_id")] if videos else []
    Video.objects.bulk_create(
        [Video(channel=channel, read_at=now, youtube_id=v["youtube_id"], **{f: v[f] for f in names}, **extra)
         for v in videos],
        update_conflicts=True, unique_fields=["channel", "youtube_id"], update_fields=[*names, "read_at"],
    )  # fmt: skip


def save_channel(workspace: Workspace, found: dict, now, **extra) -> Channel:
    return Channel.objects.update_or_create(
        workspace=workspace, youtube_id=found["id"], defaults={**channel_fields(found), "read_at": now, **extra}
    )[0]


def read_channel(workspace: Workspace, youtube: YouTube, found: dict) -> Channel:
    """Everything a watched channel put out lately."""
    now = timezone.now()
    lists = [youtube.latest(found["id"], short) for short in (False, True)]
    videos = [compare(video, videos, now) for videos in lists for video in videos]
    if not videos:
        raise YouTubeError("This channel has no public videos.")
    with transaction.atomic():
        channel = save_channel(workspace, found, now, watched=True, problem="")
        channel.videos.filter(topic=None).exclude(youtube_id__in=[v["youtube_id"] for v in videos]).delete()
        save_videos(channel, videos, now)
    return channel


def add_channel(workspace: Workspace, text: str) -> Channel:
    if workspace.channels.filter(watched=True).count() >= MAX_CHANNELS:
        raise HttpError(400, f"You can watch {MAX_CHANNELS} channels. Remove one first.")
    youtube = youtube_for(workspace.owner)
    try:
        found = youtube.find(text)
        if workspace.channels.filter(youtube_id=found["id"], watched=True).exists():
            raise HttpError(400, "You already watch this channel.")
        return read_channel(workspace, youtube, found)
    except YouTubeError as error:
        raise HttpError(400, str(error)) from None


def search(youtube: YouTube, words: str, now) -> list[tuple[dict, dict]]:
    """Videos on a topic that did far better than their own channel's usual, each with its channel. About 30 calls."""
    videos = [v for v in youtube.search(words, now - LOOK_BACK) if v["views"] >= MIN_VIEWS]
    channels = {row["id"]: row for row in youtube.channels(sorted({v["channel_id"] for v in videos}))}

    def promise(video: dict) -> float:
        """Against the channel's average ever, which costs nothing more to know. Only decides what to check."""
        numbers = channels[video["channel_id"]].get("statistics", {})
        return video["views"] * int(numbers.get("videoCount") or 1) / (int(numbers.get("viewCount") or 0) or 1)

    likely = sorted((v for v in videos if v["channel_id"] in channels), key=promise, reverse=True)[:CHECKED]

    def check(video: dict) -> dict:
        others = youtube.latest(video["channel_id"], True) if video["is_short"] else []
        # A short video on a channel without Shorts is an ordinary one.
        return compare({**video, "is_short": bool(others)}, others or youtube.latest(video["channel_id"], False), now)

    with ThreadPoolExecutor(5) as pool:
        checked = list(pool.map(check, likely))
    return [(video, channels[video["channel_id"]]) for video in checked if stands_out(video)]


def read_topic(topic: Topic, youtube: YouTube) -> Topic:
    """Adds what it finds to what earlier weeks found."""
    now = timezone.now()
    found = search(youtube, topic.text, now)
    with transaction.atomic():
        topic.read_at, topic.problem = now, ""
        topic.save()
        for video, channel in found:
            save_videos(save_channel(topic.workspace, channel, now), [video], now, topic=topic)
    return topic


def add_topic(workspace: Workspace, text: str) -> Topic:
    text = " ".join(text.split())
    if len(text) < 3:
        raise HttpError(400, "Write what your buyers would search for.")
    if workspace.topics.filter(text__iexact=text).exists():
        raise HttpError(400, "You already have this topic.")
    if workspace.topics.count() >= MAX_TOPICS:
        raise HttpError(400, f"You can have {MAX_TOPICS} topics. Remove one first.")
    try:
        return read_topic(Topic(workspace=workspace, text=text), youtube_for(workspace.owner))
    except YouTubeError as error:
        raise HttpError(400, str(error)) from None


WELCOME_VIDEOS = 12
WELCOME_TOPICS = 4
TOPICS = """People watch YouTube to solve the problem this product is about. Return JSON:
{"topics": ["..."]}, 5 short searches its buyers would type there, in their words, without the product's name."""

CHOOSE = """You help the maker of a small product decide which YouTube videos to learn from.

You get the product and a numbered list of videos that got far more views than their channel usually does. Choose the
{count} that would help this maker most, best first: the viewers are the product's buyers, and the idea can be remade
for this product. Leave out any whose viewers would never buy it, even if that leaves fewer.

Return JSON: {{"videos": [{{"id": 3, "why": ""}}]}}
- why: one short, plain sentence on what made it work and why these buyers care.
- No em dashes, exclamation marks or buzzwords."""


def fill_welcome(workspace: Workspace) -> None:
    """Searches what their buyers look for, and keeps the videos worth learning from for this product."""
    product = about(workspace)
    texts = workspace.video_topics or (ai.ask_json(TOPICS, product, max_tokens=500, by=workspace.owner) or {}).get(
        "topics"
    )
    texts = [clean(t, 100) for t in texts if clean(t, 100)] if isinstance(texts, list) else []
    if not texts:
        texts = [audience.name[:100] for audience in workspace.audiences.all()]
    if not workspace.video_topics:
        Workspace.objects.filter(pk=workspace.pk).update(video_topics=texts[:6])
    youtube = our_youtube()
    for text in texts[:WELCOME_TOPICS]:
        try:
            read_topic(Topic(workspace=workspace, text=text), youtube)
        except YouTubeError:
            break
        if outliers(workspace).count() >= WELCOME_VIDEOS * 2:
            break
    found = list(outliers(workspace)[: WELCOME_VIDEOS * 4])
    if not found:
        return
    kept = choose(product, found)
    Video.objects.filter(channel__workspace=workspace).exclude(pk__in=[v.pk for v in kept]).update(hidden=True)
    Video.objects.bulk_update(kept, ["why"])


def choose(product: str, found: list[Video]) -> list[Video]:
    lines = [product, "", "VIDEOS:"]
    lines += [
        f"{n}. {v.title} ({v.channel.title}, {v.views} views, usually {v.usual_views})" for n, v in enumerate(found, 1)
    ]
    answer = ai.ask_json(CHOOSE.format(count=WELCOME_VIDEOS), "\n".join(lines), max_tokens=2500) or {}
    kept = {}
    for row in answer.get("videos") if isinstance(answer.get("videos"), list) else []:
        number = row.get("id") if isinstance(row, dict) else None
        if isinstance(number, int) and 1 <= number <= len(found):
            video = found[number - 1]
            video.why = clean(row.get("why"), 300)
            kept[video.pk] = video
    return list(kept.values())[:WELCOME_VIDEOS] or found[:WELCOME_VIDEOS]


def suggested_topics(workspace: Workspace) -> list[str]:
    """What the website told us their buyers look for, or else who those buyers are."""
    have = {t.text.lower() for t in workspace.topics.all()}
    ideas = workspace.video_topics or [audience.name for audience in workspace.audiences.all()]
    return [idea for idea in ideas if idea.lower() not in have][:6]


def outliers(workspace: Workspace):
    """The videos that did far better than their channel's usual, the furthest first."""
    return (
        Video.objects.filter(
            channel__workspace=workspace, times_usual__gte=STANDS_OUT, views__gte=MIN_VIEWS, hidden=False
        )
        .select_related("channel")
        .order_by("-times_usual", "id")
    )


def add_idea(workspace: Workspace, video_ids: list[int], **fields) -> Idea:
    if workspace.ideas.filter(status=Idea.Status.WAITING).count() >= MAX_IDEAS:
        raise HttpError(400, f"There are already {MAX_IDEAS} ideas waiting. Look at those first.")
    videos = Video.objects.filter(channel__workspace=workspace, pk__in=video_ids)
    if len(videos) != len(set(video_ids)):
        raise HttpError(400, "One of those videos isn't in this product's list.")
    fields = {name: value.strip() for name, value in fields.items()}
    if workspace.ideas.filter(title__iexact=fields["title"]).exists():
        raise HttpError(400, "There is already an idea with this title.")
    with transaction.atomic():
        idea = Idea.objects.create(workspace=workspace, **fields)
        idea.videos.set(videos)
    return idea


def move_idea(workspace: Workspace, idea_id: int, status: str, reason: str = "", link: str = "") -> Idea:
    idea = get_object_or_404(workspace.ideas, pk=idea_id)
    idea.status = status
    idea.reason = reason if status == Idea.Status.SKIPPED else ""
    idea.link = link if status == Idea.Status.MADE else ""
    idea.save(update_fields=["status", "reason", "link", "updated_at"])
    return idea
