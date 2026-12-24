"""What the paid plan may use in a month."""

from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from apps.accounts import usage
from apps.accounts.models import Usage
from apps.reddit.models import Search
from apps.videos.models import Topic
from apps.x.models import XSearch

from .test_reddit import FakeReddit, picks, row
from .test_videos import FakeYouTube
from .test_x import FakeX

Kind = Usage.Kind


@pytest.fixture(autouse=True)
def paid(user):
    user.paid = True
    user.email_confirmed_at = timezone.now()
    user.save()


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}"


@pytest.fixture
def other(user):
    """Their second product."""
    return f"/workspaces/{user.workspaces.create(name='Other', reading='done').key}"


@pytest.fixture
def run(api, django_capture_on_commit_callbacks):
    def click(path, body=None):
        with django_capture_on_commit_callbacks(execute=True):
            return api("POST", path, body)

    return click


@pytest.fixture
def x(fake_web, settings):
    settings.X_BEARER_TOKEN = "our-token"
    return FakeX(fake_web)


@pytest.fixture
def tea(fake_web, settings):
    settings.YOUTUBE_API_KEY = "our-key"
    return FakeYouTube(fake_web, long=[(1000, 30)] * 6 + [(12000, 20)], short=[])


def balance(user, settings, left):
    """Leaves this many credits."""
    settings.CREDITS_PER_MONTH = usage.used(user) + left


def test_no_way_of_using_it_costs_more_than_we_allow(settings):
    from apps.reddit import source
    from apps.x import services as x

    price = settings.CREDITS
    # What each costs us, in dollars, for one credit. An email is found one time in three, after two checks at Reoon.
    each = {
        "subreddit": source.POSTS * 0.002 / price["subreddit"],
        **{x.TAKES[kind]: x.CENTS[kind] / 100 / price[x.TAKES[kind]] for kind in x.TAKES},
        "email": (0.00975 + 3 * 2 * 0.0012) / price["email"],
        "people": (25 * 0.02 * 0.00975 + 0.005 + 0.002) / price["people"],
        # 5 companies, looked at twice, 5 people each.
        "companies": 5 * 2 * 5 * 0.02 * 0.00975 / price["companies"],
        "check": 0.0012 / price["check"],
    }
    # Leaves room for AI, at about $0.15.
    assert settings.CREDITS_PER_MONTH * max(each.values()) < 19 * 0.4 - 0.15
    assert settings.PRO_CREDITS_PER_MONTH * max(each.values()) <= 50
    # What we promise at most, with one address in three found and 10 people for each search.
    email = price["email"] + 0.3 * price["people"]
    assert 250 * email < settings.CREDITS_PER_MONTH and 1500 * email < settings.PRO_CREDITS_PER_MONTH


def test_pro_may_do_more_in_a_day(user, settings):
    user.paid, user.plan = False, "pro"
    # Only while they pay.
    assert usage.a_day(user, 50) == 50 and usage.limit(user) < 10
    user.paid = True
    assert usage.a_day(user, 50) == 150 and usage.limit(user) == settings.PRO_CREDITS_PER_MONTH


def test_the_last_ones_are_given_once_and_a_new_month_starts_over(user, settings, monkeypatch):
    settings.CREDITS_PER_MONTH = 3
    assert [usage.spend(user, kind, n) for kind, n in ((Kind.X, 2), (Kind.EMAILS, 2), (Kind.EMAILS, 1))] == [
        True,
        False,
        True,
    ]
    assert usage.left(user) == 0 and "all 3 credits" in usage.too_few(user, 2)
    usage.give_back(user, Kind.X, 1)
    assert usage.left(user) == 1 and "takes 2 credits, and you have 1 left" in usage.too_few(user, 2)
    monkeypatch.setattr(usage.timezone, "now", lambda: datetime(2031, 12, 9, tzinfo=UTC))
    assert usage.left(user) == 3
    assert "January 1" in usage.too_few(user, 5)


def test_the_free_plan_has_no_month(api, path, user):
    user.paid = False
    user.save()
    assert [api("GET", f"{path}/{page}")[1]["month"] for page in ("reddit", "x", "youtube", "outreach")] == [None] * 4


def test_reddit_takes_credits_for_what_it_read(api, path, other, run, fake_web, settings, user, workspace):
    settings.APIFY_API_KEY, settings.OPENROUTER_API_KEY = "secret-token", "k"
    settings.CREDITS_PER_MONTH = 9
    reddit = FakeReddit(fake_web, {"hiring": [row("a1")]})
    workspace.subreddits.create(name="hiring")
    reddit.status = "FAILED"
    run(f"{path}/reddit/search")
    assert api("GET", f"{path}/reddit")[1]["month"] == {"used": 0, "limit": 9}
    reddit.status = "SUCCEEDED"
    fake_web.ai(*picks((1, "yes")))
    run(f"{path}/reddit/search")
    # The same balance on every page of every product.
    pages = [api("GET", f"{other}/{page}")[1]["month"]["used"] for page in ("reddit", "x", "outreach")]
    assert pages == [4, 4, 4]
    # Their other product has no subreddits yet, so we'd choose 3.
    asked = len(reddit.asked)
    status, body = run(f"{other}/reddit/search")
    assert status == 400 and "takes 12 credits, and you have 5 left" in body["detail"] and len(reddit.asked) == asked


def test_a_lost_reddit_search_gives_its_credits_back_once(api, path, user, workspace):
    usage.spend(user, Kind.REDDIT, 12)
    search = Search.objects.create(user=user, workspace=workspace, status="looking", credits=12)
    Search.objects.update(created_at=timezone.now() - timedelta(hours=1))
    assert [api("GET", f"{path}/reddit")[1]["month"]["used"] for _ in range(2)] == [0, 0]
    # The task turns out to be alive after all.
    usage.spend(user, Kind.X, 12)
    from apps.reddit.services import settle

    settle(search)
    assert usage.used(user) == 12


def test_x_takes_more_for_an_account_and_none_for_nothing(api, path, other, x, user, settings):
    used = lambda: api("GET", f"{other}/x")[1]["month"]["used"]  # noqa: E731
    assert api("POST", f"{path}/x/topics", {"topic": "tea"})[0] == 200
    assert used() == 6
    rows, x.rows = x.rows, []
    api("POST", f"{path}/x/topics", {"topic": "coffee"})
    assert used() == 6
    x.answer("tweets/search/recent", lambda: {}, status=429)
    assert api("POST", f"{path}/x/topics", {"topic": "cups"})[0] == 400
    assert used() == 6
    x.rows = rows
    assert api("POST", f"{path}/x/accounts", {"account": "@teaman"})[0] == 200
    assert used() == 18
    # Too few for an account, and finding out who it is would cost us too.
    balance(user, settings, 11)
    asked = len(x.asked)
    status, body = api("POST", f"{other}/x/accounts", {"account": "@teaman"})
    assert status == 400 and "you have 11 left" in body["detail"] and len(x.asked) == asked


def test_a_look_on_x_ends_when_the_credits_do(api, path, x, run, settings):
    settings.CREDITS_PER_MONTH = 18
    for topic in ("tea", "coffee"):
        api("POST", f"{path}/x/topics", {"topic": topic})
    XSearch.objects.update(read_at=timezone.now() - timedelta(days=2))
    assert run(f"{path}/x/look")[0] == 200
    page = api("GET", f"{path}/x")[1]
    assert page["month"] == {"used": 18, "limit": 18}
    assert "all 18 credits" in page["note"] and "all 18 credits" in page["blocked"]
    # Nothing is wrong with the topic itself.
    assert [s["problem"] for s in page["searches"]] == ["", ""]


def test_the_billing_page_shows_where_credits_went(api, path, user, tea):
    this = usage.this_month()
    api("POST", f"{path}/youtube/topics", {"topic": "tea for teams"})
    usage.spend(user, Kind.X, 18)
    for months, kind, used in ((40, Kind.EMAILS, 100), (40, Kind.X, 6), (400, Kind.X, 0)):
        user.usage.create(kind=kind, used=used, month=(this - timedelta(days=months)).replace(day=1))
    page = api("GET", "/usage")[1]
    assert (page["used"], page["limit"], page["paid"]) == (20, 750, True)
    assert {k["kind"]: k["used"] for k in page["kinds"]} == {"x": 18, "youtube": 2, "reddit": 0, "emails": 0}
    assert [m["used"] for m in page["earlier"]] == [106]
    assert page["resets_on"] > str(this) and page["prices"]["email"] == 2
    # After leaving the paid plan, only what the free one gives counts.
    user.paid = False
    user.save()
    page = api("GET", "/usage")[1]
    assert (page["used"], page["limit"], page["resets_on"]) == (6, 6, None)


def test_youtube_takes_credits(api, path, other, tea, user, settings):
    settings.CREDITS_PER_MONTH = 3
    assert api("POST", f"{path}/youtube/topics", {"topic": "tea for teams"})[0] == 200
    assert api("GET", f"{other}/youtube")[1]["month"] == {"used": 2, "limit": 3}
    status, body = api("POST", f"{other}/youtube/topics", {"topic": "tea for one"})
    assert status == 400 and "you have 1 left" in body["detail"]
    # Channels aren't searches.
    assert api("POST", f"{path}/youtube/channels", {"channel": "@tea"})[0] == 200
    assert usage.used(user) == 2


def test_a_visit_does_not_use_up_credits(api, path, tea, run, settings, django_capture_on_commit_callbacks):
    settings.CREDITS_PER_MONTH = 4
    api("POST", f"{path}/youtube/topics", {"topic": "tea for teams"})
    Topic.objects.update(read_at=timezone.now() - timedelta(days=8))
    with django_capture_on_commit_callbacks(execute=True):
        page = api("GET", f"{path}/youtube")[1]
    assert page["month"]["used"] == 2 and not page["refreshing"]
    # A click does, until there are none.
    assert run(f"{path}/youtube/refresh")[0] == 200
    Topic.objects.update(read_at=timezone.now() - timedelta(days=2))
    status, body = run(f"{path}/youtube/refresh")
    assert status == 400 and "all 4 credits" in body["detail"]
    assert Topic.objects.get().problem == ""


def test_an_email_takes_credits_only_when_it_is_found(api, path, other, run, user, settings, fake_web):
    settings.CREDITS_PER_MONTH = 3
    fake_web.mail()
    fake_web.add("https://one.test/", "nothing here")
    fake_web.add("https://two.test/", '<a href="mailto:anna@two.test">x</a>')
    used = lambda: api("GET", f"{other}/outreach")[1]["month"]["used"]  # noqa: E731
    assert run(f"{path}/outreach", {"website": "one.test"})[0] == 200
    assert used() == 0
    assert run(f"{path}/outreach", {"website": "two.test"})[0] == 200
    assert used() == 2
    status, body = run(f"{other}/outreach", {"website": "three.test"})
    assert status == 429 and "you have 1 left" in body["detail"]
    # An address they have needs no lookup.
    assert run(f"{other}/outreach", {"website": "two.com", "email": "hi@two.com"})[0] == 200
    assert used() == 2
