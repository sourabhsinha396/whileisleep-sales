from django.core.cache import cache
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from pydantic import Field

from apps.accounts import usage
from apps.accounts.usage import UsageOut
from apps.workspaces.apis import get_workspace
from apps.workspaces.models import Workspace

from . import services
from .models import XDraft, XPost, XSearch
from .tasks import looking, start

api = Router(tags=["x"])
PAGE = 200
MAX_TEXT = 4000


class SearchOut(Schema):
    id: int
    kind: XSearch.Kind
    text: str
    author: str
    problem: str
    found: int


class PostOut(Schema):
    id: int
    url: str
    text: str
    # Empty when a topic found it, as are the other things about the account.
    handle: str
    author: str
    avatar_url: str
    followers: int | None
    published_at: str
    views: int
    likes: int
    replies: int
    usual_views: int | None
    times_usual: float | None


class DraftOut(Schema):
    id: int
    is_reply: bool
    text: str
    status: XDraft.Status
    source_id: str
    source_handle: str
    # The post it comes from, while we still have it: they go after a month.
    post: PostOut | None = None


class PageOut(Schema):
    looking: bool
    # Why the last look didn't work.
    note: str
    # Why they can't look again now. '' when they can.
    blocked: str
    # None on the free plan. An account takes 2.
    month: UsageOut | None
    searches: list[SearchOut]
    posts: list[PostOut]
    drafts: list[DraftOut]


class TopicIn(Schema):
    topic: str = Field(min_length=3, max_length=100, description="Two or three words. A post must have all of them")


class AccountIn(Schema):
    account: str = Field(min_length=2, max_length=200, description="A link such as https://x.com/name, or @name")


class DraftIn(Schema):
    text: str = Field(min_length=1, max_length=MAX_TEXT, description="Up to 280 characters, unless they pay for X")
    post: int | None = Field(None, description="The id of the post it comes from, or replies to")
    is_reply: bool = False


class DraftChange(Schema):
    text: str | None = Field(None, max_length=MAX_TEXT)
    status: XDraft.Status | None = None


def post_out(post: XPost) -> dict:
    names = [name for name in PostOut.model_fields if name not in ("url", "published_at")]
    return {
        **{name: getattr(post, name) for name in names},
        "url": f"https://x.com/{post.handle or 'i'}/status/{post.x_id}",
        "published_at": post.published_at.isoformat(),
    }


def drafts_out(workspace: Workspace) -> list[dict]:
    drafts = list(workspace.x_drafts.exclude(status=XDraft.Status.REMOVED)[:PAGE])
    posts = {post.x_id: post_out(post) for post in workspace.x_posts.filter(x_id__in=[d.source_id for d in drafts])}
    names = [name for name in DraftOut.model_fields if name != "post"]
    return [{name: getattr(d, name) for name in names} | {"post": posts.get(d.source_id)} for d in drafts]


@api.get("/workspaces/{key}/x", response=PageOut)
def page(request, key: str):
    workspace = get_workspace(request, key)
    good = Q(kind=XSearch.Kind.TOPIC) | Q(posts__times_usual__gte=services.STANDS_OUT)
    return {
        "looking": looking(workspace),
        "note": cache.get(f"x-note:{workspace.pk}") or "",
        "blocked": services.why_not(workspace),
        "month": usage.shown(workspace.owner),
        "searches": workspace.x_searches.annotate(found=Count("posts", filter=good)),
        "posts": [post_out(post) for post in services.good_posts(workspace)[:PAGE]],
        "drafts": drafts_out(workspace),
    }


@api.post("/workspaces/{key}/x/look")
def look(request, key: str):
    start(get_workspace(request, key))
    return {"ok": True}


@api.post("/workspaces/{key}/x/topics")
def add_topic(request, key: str, data: TopicIn):
    """Searches at once, which takes a few seconds."""
    search = services.add_topic(get_workspace(request, key), data.topic)
    return {"id": search.id, "found": search.posts.count()}


@api.post("/workspaces/{key}/x/accounts")
def add_account(request, key: str, data: AccountIn):
    workspace = get_workspace(request, key)
    search = services.add_account(workspace, data.account)
    return {"id": search.id, "found": services.good_posts(workspace).filter(search=search).count()}


@api.delete("/workspaces/{key}/x/searches/{search_id}")
def remove_search(request, key: str, search_id: int):
    get_object_or_404(get_workspace(request, key).x_searches, pk=search_id).delete()
    return {"ok": True}


@api.post("/workspaces/{key}/x/drafts", response=DraftOut)
def add_draft(request, key: str, data: DraftIn):
    return services.add_draft(get_workspace(request, key), data.text, data.post, data.is_reply)


@api.post("/workspaces/{key}/x/drafts/{draft_id}", response=DraftOut)
def change_draft(request, key: str, draft_id: int, data: DraftChange):
    return services.change_draft(get_workspace(request, key), draft_id, data.text, data.status)
