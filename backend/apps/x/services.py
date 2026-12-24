"""What people, and their agents, can do with X. Reading costs us money, so it happens at signup and when they ask."""

import re
from datetime import timedelta
from statistics import median

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts import keys, usage
from apps.accounts.models import User
from apps.workspaces.models import Workspace
from apps.workspaces.reading import about, clean
from config import ai

from .client import UsedUp, X, XError
from .models import XDraft, XPost, XSearch

Kind = XSearch.Kind
LIMITS = {Kind.TOPIC: 3, Kind.ACCOUNT: 2}
MAX_DRAFTS = 50
# How many posts one look reads, at half a cent each. X doesn't search for fewer than 10.
POSTS = {Kind.TOPIC: 10, Kind.ACCOUNT: 20}
CENTS = {Kind.TOPIC: 5, Kind.ACCOUNT: 11}
# What each takes from the paid plan's credits.
TAKES = {Kind.TOPIC: "x_topic", Kind.ACCOUNT: "x_account"}
# For one customer in a day, over all their products.
CENTS_PER_DAY = 40
# What the free plan gets, once, from at most this many topics.
FREE_POSTS = 5
FIRST_TOPICS = 2
# An account's post stands out from this many times its usual views. Its newest are still collecting them.
STANDS_OUT = 2
SETTLED = timedelta(days=2)
MIN_HISTORY = 5
# How often the paid plan may look.
AGAIN_AFTER = timedelta(days=1)


TOPICS = """People post on X about the problem this product solves. Return JSON:
{"topics": ["..."]}, 3 searches that find posts by or for its buyers, the likeliest first.
A post must contain every word, so each search is 2 everyday words, without the product's name."""

CHOOSE = """You help the maker of a small product find posts on X where a reply of theirs would be welcome and seen by
people who may buy.

You get the product and a numbered list of posts. Choose those worth replying to, best first: a question, an opinion or
a story about something this maker knows. Leave out adverts, giveaways, lists of links, and anything about another
subject, even if that leaves none.

Return JSON: {"posts": [3, 1]}"""


def available(user: User | None = None) -> bool:
    return bool(keys.key_for(user, keys.S.X))


def on_plan(user: User) -> bool:
    """On a paid plan, or with their own keys."""
    return keys.full(user, keys.S.X)


def why_not(workspace: Workspace) -> str:
    """What stands in the way of a new look. '' when nothing does."""
    user = workspace.owner
    if not available(user):
        return "X isn't available right now."
    if on_plan(user):
        if not usage.enough(user, usage.Kind.X, usage.price("x_topic")):
            return usage.too_few(user, usage.price("x_topic"))
        if workspace.x_searches.exists() and not due(workspace).exists():
            return "You can look once a day. New posts tomorrow."
        return ""
    if user.x_free_at:
        return (
            f"The free plan finds {FREE_POSTS} posts once. On the paid plan you can look every day, while you have "
            "credits. With your own X and OpenRouter keys you can too. Both are in Settings."
            f"{keys.missing(user, keys.S.X)}"
        )
    return ""


def claim_free(user: User) -> bool:
    """Two clicks at once must not both get it."""
    return bool(User.objects.filter(pk=user.pk, x_free_at=None).update(x_free_at=timezone.now()))


def give_back(user: User) -> None:
    """X returned nothing, so nothing was paid."""
    User.objects.filter(pk=user.pk).update(x_free_at=None)


def spend(workspace: Workspace, kind: str) -> None:
    """Keeps what X costs us in a day within bounds. On their own key it costs us nothing."""
    if keys.using(workspace.owner, keys.S.X):
        return
    today = f"{timezone.now():%Y-%m-%d}"
    for name, most, says in (
        (
            f"x-cents:{workspace.owner_id}:{today}",
            usage.a_day(workspace.owner, CENTS_PER_DAY),
            "That's enough looking for today. Try again tomorrow.",
        ),
        (f"x-cents:{today}", settings.X_CENTS_PER_DAY, "X isn't available right now. Try again tomorrow."),
    ):
        cache.add(name, 0, 60 * 60 * 25)
        if cache.incr(name, CENTS[kind]) > most:
            cache.decr(name, CENTS[kind])
            raise XError(says)


def ask(workspace: Workspace, kind: str, get) -> list[dict]:
    """Takes it from the month, and puts it back when X returns nothing, because then we pay nothing."""
    user, amount = workspace.owner, usage.price(TAKES[kind])
    paid = on_plan(user)
    if paid and not usage.spend(user, usage.Kind.X, amount):
        raise UsedUp(usage.too_few(user, amount))
    got = []
    try:
        spend(workspace, kind)
        got = get()
    finally:
        if paid and not got:
            usage.give_back(user, usage.Kind.X, amount)
    return got


def compare(posts: list[dict], now) -> list[dict]:
    """Sets each of an account's posts against its others."""

    def one(post: dict) -> dict:
        views = [p["views"] for p in posts if p is not post and p["published_at"] <= now - SETTLED]
        usual = int(median(views)) if len(views) >= MIN_HISTORY else None
        return {**post, "usual_views": usual, "times_usual": round(post["views"] / usual, 2) if usual else None}

    return [one(post) for post in posts]


def choose(workspace: Workspace, rows: list[dict], most: int) -> list[dict]:
    """Those worth a reply from this product's maker."""
    if not rows:
        return []
    lines = [about(workspace), "", "POSTS:"] + [f"{n}. {row['text'][:600]}" for n, row in enumerate(rows, 1)]
    answer = ai.ask_json(CHOOSE, "\n".join(lines), max_tokens=300, by=workspace.owner)
    if not isinstance((answer or {}).get("posts"), list):
        # Without an answer, the most viewed.
        return sorted(rows, key=lambda row: -row["views"])[:most]
    numbers = [n for n in answer["posts"] if isinstance(n, int) and 1 <= n <= len(rows)]
    return [rows[n - 1] for n in dict.fromkeys(numbers)][:most]


def read(search: XSearch, most: int = POSTS[Kind.TOPIC]) -> int:
    """Looks, and keeps what is worth it. Returns how many posts X gave us, which is what we pay for."""
    owner = search.workspace.owner
    if not available(owner):
        raise XError("X isn't available right now.")
    x, now = X(keys.key_for(owner, keys.S.X)), timezone.now()
    if search.kind == Kind.TOPIC:
        got = ask(search.workspace, search.kind, lambda: x.search(search.text, POSTS[Kind.TOPIC]))
        rows, keep = choose(search.workspace, got, most), []
    else:
        person = {
            "handle": search.text,
            "author": search.author,
            "avatar_url": search.avatar_url,
            "followers": search.followers,
        }
        got = ask(search.workspace, search.kind, lambda: x.latest(search.author_id, POSTS[Kind.ACCOUNT]))
        rows = [{**person, **post} for post in compare(got, now)]
        # A topic doesn't know these, so it leaves them alone.
        keep = [*person, "usual_views", "times_usual"]
    with transaction.atomic():
        search.read_at, search.problem = now, ""
        search.save()
        XPost.objects.bulk_create(
            [
                XPost(
                    workspace=search.workspace,
                    search=search,
                    read_at=now,
                    **{k: v for k, v in row.items() if k != "author_id"},
                )
                for row in rows
            ],
            update_conflicts=True,
            unique_fields=["workspace", "x_id"],
            update_fields=["text", "views", "likes", "replies", "read_at", *keep],
        )
    return len(got)


def check_room(workspace: Workspace, kind: str, name: str) -> None:
    if workspace.x_searches.filter(kind=kind).count() >= LIMITS[kind]:
        raise HttpError(400, f"You can have {LIMITS[kind]} {name}s. Remove one first.")


def add_topic(workspace: Workspace, text: str) -> XSearch:
    text = plain(text)
    if len(text) < 3:
        raise HttpError(400, "Write two or three words your buyers would use.")
    check_room(workspace, Kind.TOPIC, "topic")
    if workspace.x_searches.filter(kind=Kind.TOPIC, text__iexact=text).exists():
        raise HttpError(400, "You already have this topic.")
    user, search = workspace.owner, XSearch(workspace=workspace, kind=Kind.TOPIC, text=text)
    # A new topic may be looked for at once on the paid plan. On the free plan it's their one look.
    paid = on_plan(user)
    if not paid and ((problem := why_not(workspace)) or not claim_free(user)):
        raise HttpError(400, problem or "You're already looking.")
    got = 0
    try:
        got = read(search, POSTS[Kind.TOPIC] if paid else FREE_POSTS)
    except XError as error:
        raise HttpError(400, str(error)) from None
    finally:
        if not got and not paid:
            give_back(user)
    return search


def plain(text: str) -> str:
    """X reads quotes, colons, brackets and a minus as commands."""
    return " ".join(re.sub(r'[":()]|(?<!\w)-|\bOR\b', " ", text).split())


def add_account(workspace: Workspace, text: str) -> XSearch:
    owner = workspace.owner
    if not on_plan(owner):
        raise HttpError(
            400,
            "Following accounts is part of the paid plan, or free with your own X and OpenRouter keys. Both are in "
            "Settings.",
        )
    if not available(owner):
        raise HttpError(400, "X isn't available right now.")
    check_room(workspace, Kind.ACCOUNT, "account")
    # Before we pay to find out who it is.
    if not usage.enough(owner, usage.Kind.X, usage.price("x_account")):
        raise HttpError(400, usage.too_few(owner, usage.price("x_account")))
    try:
        found = X(keys.key_for(owner, keys.S.X)).find(text)
        if workspace.x_searches.filter(kind=Kind.ACCOUNT, author_id=found["author_id"]).exists():
            raise HttpError(400, "You already follow this account.")
        search = XSearch(workspace=workspace, kind=Kind.ACCOUNT, text=found.pop("handle"), **found)
        read(search)
    except XError as error:
        raise HttpError(400, str(error)) from None
    return search


def find_first(workspace: Workspace) -> int:
    """Works out what their buyers talk about, and looks for it. Returns how many posts X gave us."""
    answer = ai.ask_json(TOPICS, about(workspace), max_tokens=300, by=workspace.owner) or {}
    topics = answer.get("topics") if isinstance(answer.get("topics"), list) else []
    topics = [text for text in (plain(clean(topic, 100)) for topic in topics) if len(text) >= 3]
    if not topics:
        raise XError("We couldn't tell what your buyers talk about. Add a topic under Searches.")
    most = POSTS[Kind.TOPIC] if on_plan(workspace.owner) else FREE_POSTS
    got = kept = 0
    for text in topics[:FIRST_TOPICS]:
        if workspace.x_searches.filter(kind=Kind.TOPIC, text__iexact=text).exists():
            continue
        search = XSearch(workspace=workspace, kind=Kind.TOPIC, text=text)
        try:
            got += read(search, most - kept)
        except XError:
            if not got:
                raise
            break
        kept += search.posts.count()
        if kept >= most:
            break
    return got


def due(workspace: Workspace):
    """The one waiting longest comes first, in case the month's searches run out."""
    return workspace.x_searches.filter(read_at__lte=timezone.now() - AGAIN_AFTER).order_by("read_at", "id")


def good_posts(workspace: Workspace):
    """What a topic found, and what did well for its account. The most viewed first."""
    return workspace.x_posts.filter(Q(search__kind=Kind.TOPIC) | Q(times_usual__gte=STANDS_OUT))


def add_draft(workspace: Workspace, text: str, post_id: int | None = None, is_reply: bool = False) -> XDraft:
    text = text.strip()
    if not text:
        raise HttpError(400, "Write something first.")
    if workspace.x_drafts.filter(status=XDraft.Status.WAITING).count() >= MAX_DRAFTS:
        raise HttpError(400, f"There are already {MAX_DRAFTS} drafts waiting. Look at those first.")
    post = workspace.x_posts.filter(pk=post_id).first() if post_id else None
    if post_id and post is None:
        raise HttpError(400, "That post isn't in this product's list.")
    if is_reply and post is None:
        raise HttpError(400, "Say which post this replies to.")
    if workspace.x_drafts.filter(text=text).exists():
        raise HttpError(400, "There is already a draft with these words.")
    source = {"source_id": post.x_id, "source_handle": post.handle} if post else {}
    return XDraft.objects.create(workspace=workspace, text=text, is_reply=is_reply, **source)


def change_draft(workspace: Workspace, draft_id: int, text: str | None, status: str | None) -> XDraft:
    draft = get_object_or_404(workspace.x_drafts, pk=draft_id)
    if text is not None:
        if not text.strip():
            raise HttpError(400, "Write something first.")
        draft.text = text.strip()
    draft.status = status or draft.status
    draft.save(update_fields=["text", "status", "updated_at"])
    return draft
