"""What a new account finds on its YouTube and Reddit pages."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.reddit.models import Post, Search
from apps.videos.models import Topic, Video
from apps.workspaces.models import Workspace
from apps.workspaces.welcome import welcome
from apps.x.models import XPost

from .test_reddit import FakeReddit, picks, row
from .test_x import FakeX

YOUTUBE = "https://www.googleapis.com/youtube/v3/"


@pytest.fixture
def youtube(fake_web, settings):
    """Each search finds 8 videos, each from a channel of its own that usually gets 1,000 views."""
    settings.YOUTUBE_API_KEY = "our-key"
    seen = {"keys": set(), "searches": []}

    def answer(run):
        def reply(request):
            seen["keys"].add(request.headers["X-Goog-Api-Key"])
            return json.dumps({"items": run(request.url.params)})

        return reply

    def search(params):
        seen["searches"].append(params["q"])
        n = len(seen["searches"])
        return [{"id": {"videoId": f"hit{n}{i}"}} for i in range(8)]

    def channel(video_id):
        return "UC" + video_id.removeprefix("hit").split("-")[0].rjust(22, "0")

    def videos(params):
        rows = []
        for video_id in params["id"].split(","):
            views = 1000 if "-" in video_id else 9000 + int(video_id[-1])
            when = (timezone.now() - timedelta(days=30)).isoformat()
            about = {"title": f"Title {video_id}", "publishedAt": when, "channelId": channel(video_id)}
            length = {"duration": "PT9M"}
            rows.append(
                {"id": video_id, "snippet": about, "statistics": {"viewCount": views}, "contentDetails": length}
            )
        return rows

    def channels(params):
        numbers = {"viewCount": "9000", "videoCount": "9"}
        return [{"id": c, "snippet": {"title": c}, "statistics": numbers} for c in params["id"].split(",")]

    def uploads(params):
        name = params["playlistId"][4:].lstrip("0")
        return [{"contentDetails": {"videoId": f"{name}-{i}"}} for i in range(6)]

    for path, run in {"search": search, "videos": videos, "channels": channels, "playlistItems": uploads}.items():
        fake_web.add(YOUTUBE + path, answer(run))
    return seen


@pytest.fixture
def reddit(fake_web, settings):
    settings.APIFY_API_KEY, settings.OPENROUTER_API_KEY = "secret-token", "k"
    posts = [row(f"p{i}", f"Question {i}") for i in range(8)]
    return FakeReddit(fake_web, {"hiring": posts, "recruiting": [], "jobs": []})


def chosen(*numbers):
    return {"videos": [{"id": n, "why": f"why {n}"} for n in numbers]}


@pytest.fixture
def start(workspace, django_capture_on_commit_callbacks):
    def run(product=workspace):
        with django_capture_on_commit_callbacks(execute=True):
            return welcome(product)

    return run


SUBREDDITS = {"subreddits": ["r/nothere", "hiring", "recruiting", "jobs"]}


def test_a_new_account_gets_12_videos_and_5_posts(api, start, youtube, reddit, fake_web, workspace):
    workspace.video_topics = ["how to hire", "coding tests", "screening", "interviews", "never searched"]
    workspace.save()
    reddit.rows["nothere"] = [{"_type": "subreddit", "_status": "not_found"}]
    fake_web.add("https://api.apify.com/v2/datasets/nothere/items", json=reddit.rows["nothere"])
    fake_web.ai(chosen(*range(20, 0, -1)), SUBREDDITS, *picks(*[(n, f"answer {'x' * n}") for n in range(1, 8)]))
    assert start()
    page = api("GET", f"/workspaces/{workspace.key}/youtube")[1]
    assert (len(page["videos"]), page["finding"], page["paid"]) == (12, False, False)
    assert all(v["why"] for v in page["videos"])
    assert youtube["keys"] == {"our-key"}
    assert youtube["searches"] == ["how to hire", "coding tests", "screening"]
    # What didn't make it is remembered, so that the next search doesn't bring it back.
    assert Video.objects.filter(hidden=True).count() == 12
    assert sum(topic["outliers"] for topic in page["topics"]) == 12

    page = api("GET", f"/workspaces/{workspace.key}/reddit")[1]
    assert len(page["posts"]) == 5 and all(p["reply"] for p in page["posts"])
    # A subreddit that doesn't exist makes way for the next one.
    assert [s["name"] for s in page["subreddits"]] == ["hiring", "recruiting", "jobs"]
    # That was the free one, even with the address unconfirmed.
    assert page["blocked"]
    today = api("GET", f"/workspaces/{workspace.key}/today")[1]
    assert (today["videos"], today["reddit_posts"], today["finding"]) == (12, 5, False)


def test_it_happens_once_per_account(start, youtube, reddit, fake_web, user, workspace):
    fake_web.ai({"topics": ["one"]}, chosen(1), SUBREDDITS, *picks((1, "a")))
    assert start()
    user.refresh_from_db()
    assert user.welcomed_at
    other = Workspace.objects.create(owner=user, name="Other", reading="done")
    assert not start(other)
    assert Search.objects.count() == 1 and Topic.objects.count() == 1


def test_a_day_has_room_for_so_many(start, youtube, reddit, settings, user):
    settings.WELCOMES_PER_DAY = 0
    assert not start()
    user.refresh_from_db()
    assert user.welcomed_at is None and youtube["searches"] == [] and reddit.asked == []


def test_without_ai_the_furthest_above_usual_are_shown(api, start, youtube, settings, workspace):
    workspace.audiences.create(name="Hiring managers")
    start()
    assert youtube["searches"] == ["Hiring managers"]
    videos = api("GET", f"/workspaces/{workspace.key}/youtube")[1]["videos"]
    assert len(videos) == 8 and videos[0]["why"] == ""


def test_signing_up_does_all_of_it(anyone, youtube, reddit, fake_web, settings, django_capture_on_commit_callbacks):
    settings.X_BEARER_TOKEN = "our-token"
    FakeX(fake_web)
    fake_web.add("https://shop.com/", "<title>Shop</title><p>Coding tests for hiring</p>")
    reading = {"name": "Shop", "about": "Tests", "video_topics": ["how to hire"], "audiences": [{"name": "Managers"}]}
    fake_web.ai(
        reading,
        chosen(1, 2),
        {"subreddits": ["hiring"]},
        *picks((1, "a")),
        {"topics": ["hiring tests"]},
        {"posts": [1, 2, 3, 4, 5, 6]},
    )
    with django_capture_on_commit_callbacks(execute=True):
        status, _ = anyone(
            "POST", "/signup", {"email": "new@shop.com", "password": "long-enough-pass", "website": "shop.com"}
        )
    assert status == 200
    assert User.objects.get(email="new@shop.com").welcomed_at
    assert (Video.objects.filter(hidden=False).count(), Post.objects.count(), XPost.objects.count()) == (2, 1, 5)


def test_while_the_website_is_read_the_pages_wait(api, workspace):
    Workspace.objects.update(reading="reading")
    assert api("GET", f"/workspaces/{workspace.key}/youtube")[1]["finding"]
    assert api("GET", f"/workspaces/{workspace.key}/reddit")[1]["looking"]
    assert api("GET", f"/workspaces/{workspace.key}/x")[1]["looking"]
