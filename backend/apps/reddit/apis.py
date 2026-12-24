from typing import Literal

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from pydantic import Field

from apps.accounts import usage
from apps.accounts.usage import UsageOut
from apps.workspaces.apis import get_workspace

from . import services
from .models import Post, Subreddit

api = Router(tags=["reddit"])
PAGE = 100


class SubredditOut(Schema):
    id: int
    name: str
    rules: str
    problem: str


class PostOut(Schema):
    id: int
    subreddit: str
    title: str
    body: str
    url: str
    score: int
    comments: int
    posted_at: str
    why: str
    mention: bool
    reply: str
    status: Post.Status


class PageOut(Schema):
    looking: bool
    # What the last search has to say, when it found nothing.
    note: str
    # Why they can't look now.
    blocked: str
    # None on the free plan.
    month: UsageOut | None
    most_subreddits: int
    subreddits: list[SubredditOut]
    posts: list[PostOut]


class SubredditIn(Schema):
    subreddit: str = Field(min_length=2, max_length=200, description="Such as r/SaaS")
    rules: str = Field("", max_length=500, description="What it allows, as far as it matters for a reply")


class RulesIn(Schema):
    rules: str = Field(max_length=500)


class ReplyIn(Schema):
    reply: str = Field(max_length=5000)


class MoveIn(Schema):
    status: Post.Status
    reason: Post.Reason | Literal[""] = ""


def post_out(post: Post) -> dict:
    fields = ("id", "subreddit", "title", "body", "url", "score", "comments", "why", "mention", "reply", "status")
    return {**{f: getattr(post, f) for f in fields}, "posted_at": post.posted_at.isoformat()}


def page_out(workspace) -> dict:
    looking = services.looking(workspace)
    last = workspace.reddit_searches.first()
    posts = workspace.reddit_posts.exclude(status=Post.Status.SKIPPED)
    return {
        "looking": looking,
        "note": last.note if last else "",
        "blocked": "" if looking else services.why_not(workspace),
        "month": usage.shown(workspace.owner),
        "most_subreddits": services.limits(workspace.owner)[0],
        "subreddits": workspace.subreddits.all(),
        "posts": [post_out(post) for post in posts[:PAGE]],
    }


@api.get("/workspaces/{key}/reddit", response=PageOut)
def page(request, key: str):
    return page_out(get_workspace(request, key))


@api.post("/workspaces/{key}/reddit/search", response=PageOut)
def search(request, key: str):
    workspace = get_workspace(request, key)
    services.start(workspace)
    return page_out(workspace)


@api.post("/workspaces/{key}/reddit/subreddits", response=SubredditOut)
def add_subreddit(request, key: str, data: SubredditIn):
    return services.add_subreddit(get_workspace(request, key), data.subreddit, data.rules)


@api.put("/workspaces/{key}/reddit/subreddits/{subreddit_id}", response=SubredditOut)
def save_rules(request, key: str, subreddit_id: int, data: RulesIn):
    subreddit: Subreddit = get_object_or_404(get_workspace(request, key).subreddits, pk=subreddit_id)
    subreddit.rules = data.rules.strip()
    subreddit.save(update_fields=["rules"])
    return subreddit


@api.delete("/workspaces/{key}/reddit/subreddits/{subreddit_id}")
def remove_subreddit(request, key: str, subreddit_id: int):
    get_object_or_404(get_workspace(request, key).subreddits, pk=subreddit_id).delete()
    return {"ok": True}


@api.put("/workspaces/{key}/reddit/posts/{post_id}/reply", response=PostOut)
def save_reply(request, key: str, post_id: int, data: ReplyIn):
    post = get_object_or_404(get_workspace(request, key).reddit_posts, pk=post_id)
    post.reply = data.reply
    post.save(update_fields=["reply", "updated_at"])
    return post_out(post)


@api.post("/workspaces/{key}/reddit/posts/{post_id}", response=PostOut)
def move_post(request, key: str, post_id: int, data: MoveIn):
    post = get_object_or_404(get_workspace(request, key).reddit_posts, pk=post_id)
    post.status = data.status
    post.reason = data.reason if data.status == Post.Status.SKIPPED else ""
    post.save(update_fields=["status", "reason", "updated_at"])
    return post_out(post)
