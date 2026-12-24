import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.x.client import full_text
from apps.x.models import XDraft, XPost, XSearch
from apps.x.tasks import forget_old_x_posts

URL = "https://api.x.com/2"
PERSON = {"id": "7", "username": "teaman", "name": "Tea Man", "public_metrics": {"followers_count": 900}}


class FakeX:
    """One account. `rows` are (id, views, days since it was posted)."""

    def __init__(self, web):
        self.web, self.keys, self.asked = web, set(), []
        self.rows = [("1", 9000, 5), *((str(n), 1000, 5) for n in range(2, 9)), ("9", 10, 0)]
        self.answer("users/by/username/teaman", lambda: {"data": PERSON})
        self.answer("users/by/username/nobody", lambda: {"errors": [{"detail": "Not found"}]})
        self.answer("users/7/tweets", lambda: {"data": self.posts()})
        self.answer("tweets/search/recent", lambda: {"data": self.posts(), "includes": {}})

    def answer(self, path, body, status=200):
        def run(request):
            self.keys.add(request.headers["Authorization"])
            self.asked.append((path, dict(request.url.params)))
            return json.dumps(body())

        self.web.add(f"{URL}/{path}", run, status=status)

    def posts(self):
        return [
            {
                "id": x_id,
                "author_id": "7",
                "text": f"Milk &amp; tea {x_id}",
                "created_at": (timezone.now() - timedelta(days=days)).isoformat(),
                "public_metrics": {"impression_count": views, "like_count": 12, "reply_count": 3},
            }
            for x_id, views, days in self.rows
        ]


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}/x"


@pytest.fixture
def x(fake_web, settings):
    settings.X_BEARER_TOKEN = "our-token"
    return FakeX(fake_web)


@pytest.fixture
def confirmed(user):
    user.email_confirmed_at = timezone.now()
    user.save()


@pytest.fixture
def paid(user):
    user.paid = True
    user.save()


@pytest.fixture
def topic(api, path, x, paid):
    assert api("POST", f"{path}/topics", {"topic": ' "loose  tea" -bags '})[1]["found"] == 9
    return XSearch.objects.get()


@pytest.fixture
def account(api, path, x, paid):
    assert api("POST", f"{path}/accounts", {"account": "https://x.com/teaman?s=20"})[1]["found"] == 1
    return XSearch.objects.get()


@pytest.fixture
def look(api, path, django_capture_on_commit_callbacks):
    def run():
        with django_capture_on_commit_callbacks(execute=True):
            return api("POST", f"{path}/look")

    return run


def yesterday():
    XSearch.objects.update(read_at=timezone.now() - timedelta(days=1))


def test_without_our_token_it_says_so(api, path, fake_web, paid):
    assert "isn't available" in api("GET", path)[1]["blocked"]
    for where, body in (("topics", {"topic": "tea"}), ("accounts", {"account": "@teaman"}), ("look", {})):
        status, answer = api("POST", f"{path}/{where}", body)
        assert status == 400 and "isn't available" in answer["detail"]
    assert fake_web.calls == []


def test_the_free_plan_gets_5_posts_once(api, path, x, look, fake_web, settings, confirmed):
    settings.OPENROUTER_API_KEY = "k"
    # The third is not a post, and the second topic isn't needed.
    sent = fake_web.ai({"topics": ["loose tea", "tea bags"]}, {"posts": [3, 1, 99, 2, 4, 5, 6]})
    assert look()[0] == 200
    page = api("GET", path)[1]
    assert x.keys == {"Bearer our-token"}
    assert {p["text"] for p in page["posts"]} == {f"Milk & tea {n}" for n in range(1, 6)}
    assert [s["text"] for s in page["searches"]] == ["loose tea"]
    assert "Milk & tea 1" in sent[1][-1]["content"]
    assert "once" in page["blocked"] and not page["looking"]
    assert api("GET", path.replace("/x", "/today"))[1]["x_posts"] == 5
    asked = len(x.asked)
    for where, body in (("look", {}), ("topics", {"topic": "tea"}), ("accounts", {"account": "@teaman"})):
        status, answer = api("POST", f"{path}/{where}", body)
        assert status == 400 and "paid plan" in answer["detail"]
    # Removing the topic doesn't bring it back.
    api("DELETE", f"{path}/searches/{page['searches'][0]['id']}")
    assert look()[0] == 400 and len(x.asked) == asked


def test_a_free_look_that_cost_nothing_can_be_tried_again(api, path, x, look, fake_web, settings, user, confirmed):
    settings.OPENROUTER_API_KEY = "k"
    fake_web.ai({"topics": ["loose tea"]}, {"nothing": 1}, {"nothing": 1})
    x.rows = []
    look()
    assert api("GET", path)[1]["blocked"] == ""
    # The model doesn't know a topic: they can add one.
    look()
    page = api("GET", path)[1]
    assert "Add a topic" in page["note"] and page["blocked"] == ""
    x.answer("tweets/search/recent", lambda: {}, status=402)
    status, body = api("POST", f"{path}/topics", {"topic": "tea"})
    # Our credits are ours to worry about.
    assert status == 400 and "credits" not in body["detail"] and "later" in body["detail"]
    user.refresh_from_db()
    assert user.x_free_at is None


def test_the_free_look_works_before_the_email_is_confirmed(api, path, x, look):
    assert api("GET", path)[1]["blocked"] == "" and look()[0] == 200


def test_on_the_free_plan_their_own_topic_is_the_one_look(api, path, x, confirmed):
    assert api("POST", f"{path}/topics", {"topic": "tea"})[1]["found"] == 5
    # Without the model, the most viewed.
    assert api("GET", path)[1]["posts"][0]["views"] == 9000
    assert api("POST", f"{path}/topics", {"topic": "coffee"})[0] == 400


def test_posts_that_do_not_fit_are_left_out(api, path, x, paid, fake_web, settings):
    settings.OPENROUTER_API_KEY = "k"
    fake_web.ai({"posts": [2]}, {"posts": []})
    assert api("POST", f"{path}/topics", {"topic": "tea"})[1]["found"] == 1
    assert api("POST", f"{path}/topics", {"topic": "coffee"})[1]["found"] == 0


def test_a_topic_finds_what_people_liked(api, path, topic, x):
    (_, asked), page = x.asked[0], api("GET", path)[1]
    assert asked["query"] == "loose tea bags -is:retweet -is:reply min_likes:10"
    assert asked["max_results"] == "10" and "expansions" not in asked
    post = page["posts"][0]
    assert post["url"] == "https://x.com/i/status/1"
    assert (post["views"], post["handle"], post["times_usual"]) == (9000, "", None)
    assert post["text"] == "Milk & tea 1"
    assert page["searches"][0]["found"] == len(page["posts"]) == 9
    status, body = api("POST", f"{path}/topics", {"topic": "Loose tea bags"})
    assert status == 400 and "already" in body["detail"]


def test_links_are_the_real_ones():
    links = {
        "urls": [
            {"url": "https://t.co/a", "expanded_url": "https://tea.com/how?a=1"},
            {"url": "https://t.co/b", "expanded_url": "https://x.com/p/photo/1", "media_key": "3_1"},
        ]
    }
    row = {"text": "Short https://t.co/a https://t.co/b", "entities": links}
    assert full_text(row) == "Short https://tea.com/how?a=1"
    long = {"text": "Long &amp; whole https://t.co/a", "entities": links}
    assert full_text({**row, "note_tweet": long}) == "Long & whole https://tea.com/how?a=1"
    assert full_text({"text": "Plain"}) == "Plain"


def test_an_account_is_compared_with_itself(api, path, account, x):
    page = api("GET", path)[1]
    assert [(p["url"], p["usual_views"], p["times_usual"]) for p in page["posts"]] == [
        ("https://x.com/teaman/status/1", 1000, 9.0)
    ]
    assert (page["searches"][0]["text"], page["searches"][0]["author"]) == ("teaman", "Tea Man")
    # A topic that finds the same post doesn't forget what is known about it.
    api("POST", f"{path}/topics", {"topic": "tea"})
    assert XPost.objects.count() == 9
    same = XPost.objects.get(x_id="1")
    assert (same.times_usual, same.handle, same.followers) == (9, "teaman", 900)
    for text, says in (("teaman", "already"), ("@nobody", "find that account"), ("x.com/home", "x.com/name")):
        status, body = api("POST", f"{path}/accounts", {"account": text})
        assert status == 400 and says in body["detail"]


def test_an_account_says_who_wrote_what_a_topic_found(api, path, topic):
    api("POST", f"{path}/accounts", {"account": "@teaman"})
    post = next(p for p in api("GET", path)[1]["posts"] if p["times_usual"])
    assert (post["handle"], post["author"], post["followers"]) == ("teaman", "Tea Man", 900)


def test_looking_costs_money_so_only_a_click_does_it(api, path, account, x, look):
    asked = len(x.asked)
    status, body = look()
    assert status == 400 and "tomorrow" in body["detail"] and api("GET", path)[1]["blocked"] == body["detail"]
    yesterday()
    # A visit doesn't look either.
    assert api("GET", path)[1]["blocked"] == ""
    assert len(x.asked) == asked
    x.rows[0] = ("1", 20000, 6)
    assert look()[0] == 200
    page = api("GET", path)[1]
    assert (page["posts"][0]["views"], page["looking"], page["note"]) == (20000, False, "")


def test_the_day_has_a_limit(api, path, x, paid, monkeypatch, settings):
    monkeypatch.setattr("apps.x.services.CENTS_PER_DAY", 5)
    assert [api("POST", f"{path}/topics", {"topic": f"tea {n}"})[0] for n in range(2)] == [200, 400]
    monkeypatch.setattr("apps.x.services.CENTS_PER_DAY", 100)
    # And one for all customers together.
    settings.X_CENTS_PER_DAY = 10
    assert [api("POST", f"{path}/topics", {"topic": f"cup {n}"})[0] for n in range(2)] == [200, 400]


@pytest.mark.parametrize(
    ("status", "kind", "says"),
    [(402, "", "later"), (403, "https://api.x.com/2/problems/spend-cap-reached", "later"), (429, "", "later"),
     (401, "", "later"), (400, "", "other words")],
)  # fmt: skip
def test_what_went_wrong_is_said(api, path, account, x, look, status, kind, says):
    yesterday()
    x.answer("users/7/tweets", lambda: {"type": kind}, status=status)
    look()
    page = api("GET", path)[1]
    assert says in page["note"] and says in page["searches"][0]["problem"]
    # What was there stays.
    assert len(page["posts"]) == 1 and not page["looking"]


def test_a_draft_from_start_to_finish(api, path, topic):
    post = XPost.objects.get(x_id="1")
    status, draft = api("POST", f"{path}/drafts", {"text": " Tea first. ", "post": post.id, "is_reply": True})
    assert status == 200
    assert (draft["text"], draft["source_id"], draft["source_handle"]) == ("Tea first.", "1", "")
    for body, says in (
        ({"text": "Tea first."}, "already"),
        ({"text": "New", "is_reply": True}, "which post"),
        ({"text": "New", "post": 999}, "isn't in"),
        ({"text": "  "}, "Write something"),
    ):
        status, answer = api("POST", f"{path}/drafts", body)
        assert status == 400 and says in answer["detail"]
    one = f"{path}/drafts/{draft['id']}"
    assert api("POST", one, {"text": "Better", "status": "waiting"})[1]["text"] == "Better"
    # Next to the post it answers, which it outlives.
    (shown,) = api("GET", path)[1]["drafts"]
    assert shown["post"]["text"] == post.text and shown["post"]["url"].endswith("/status/1")
    XPost.objects.update(read_at=timezone.now() - timedelta(days=31))
    forget_old_x_posts()
    page = api("GET", path)[1]
    assert page["posts"] == [] and page["drafts"][0]["text"] == "Better"
    assert page["drafts"][0]["post"] is None
    api("POST", one, {"status": "removed"})
    assert api("GET", path)[1]["drafts"] == []


def test_a_search_goes_with_its_posts(api, path, topic, anyone):
    assert api("DELETE", f"{path}/searches/{topic.id}")[0] == 200
    assert not XPost.objects.exists()


def test_others_cannot_see_or_change_it(anyone, path, topic):
    User.objects.create_user("other@shop.com", "long-enough-pass")
    anyone("POST", "/login", {"email": "other@shop.com", "password": "long-enough-pass"})
    assert anyone("GET", path)[0] == 404
    assert anyone("DELETE", f"{path}/searches/{topic.id}")[0] == 404
    assert anyone("POST", f"{path}/drafts", {"text": "Hi"})[0] == 404
    assert not XDraft.objects.exists()
