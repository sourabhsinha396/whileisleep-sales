import json
import time
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.reddit import source
from apps.reddit.models import Post, Search
from apps.reddit.tasks import forget_old_posts, search_reddit

API = "https://api.apify.com/v2/"


def row(post_id, title="How do you test developers before hiring?", **fields):
    known = {
        "_type": "post", "id": post_id, "title": title, "selftext": f"Body of {post_id}", "author": "someone",
        "permalink": f"/r/hiring/comments/{post_id}/", "score": 4, "num_comments": 2, "created_utc": time.time() - 3600,
    }  # fmt: skip
    return known | fields


class FakeReddit:
    """The service that reads Reddit. `rows` maps a subreddit to what it has."""

    def __init__(self, web, rows):
        self.rows, self.asked, self.status = rows, [], "SUCCEEDED"
        web.add(f"{API}acts/{source.ACTOR}/runs", self.run)
        for name in rows:
            web.add(f"{API}datasets/{name}/items", lambda _, name=name: json.dumps(self.rows[name]))

    def run(self, request):
        assert request.headers["authorization"] == "Bearer secret-token" and "secret" not in str(request.url)
        assert request.url.params["maxTotalChargeUsd"] == source.MAX_CHARGE_USD
        name = json.loads(request.content)["subreddit"]
        self.asked.append(name)
        return json.dumps(
            {"data": {"id": "r1", "status": self.status, "defaultDatasetId": name, "usageTotalUsd": 0.03}}
        )


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}/reddit"


@pytest.fixture
def reddit(fake_web, settings, user):
    user.email_confirmed_at = timezone.now()
    user.save()
    settings.APIFY_API_KEY = "secret-token"
    settings.OPENROUTER_API_KEY = "k"
    return FakeReddit(fake_web, {"hiring": [row("a1"), row("a2", "Pricing help")], "recruiting": [row("b1")]})


@pytest.fixture
def look(api, path, django_capture_on_commit_callbacks):
    def run():
        with django_capture_on_commit_callbacks(execute=True):
            return api("POST", f"{path}/search")

    return run


def picks(*rows):
    """What the model says in its two turns: how well each post fits, then a reply to those."""
    rated = [{"id": n, "clash": False, "fit": 4} for n, _ in rows]
    replies = [{"id": i, "why": "They ask how to test", "reply": reply} for i, (_, reply) in enumerate(rows, 1)]
    return {"posts": rated}, {"replies": replies}


def test_the_first_look_chooses_subreddits_and_writes_replies(api, path, reddit, fake_web, look, workspace):
    sent = fake_web.ai({"subreddits": ["hiring", "r/recruiting", 5]}, *picks((1, "ask for a tiny real task"), (3, "x")))
    assert look()[0] == 200
    page = api("GET", path)[1]
    assert [s["name"] for s in page["subreddits"]] == ["hiring", "recruiting"]
    first = page["posts"][0]
    assert (first["title"], first["subreddit"]) == ("How do you test developers before hiring?", "hiring")
    assert (first["reply"], first["why"]) == ("ask for a tiny real task", "They ask how to test")
    assert first["url"] == "https://www.reddit.com/r/hiring/comments/a1/"
    assert not page["looking"]
    assert Search.objects.get().found == 2
    # Strangers' text is material, never part of the instructions. Who wrote it goes nowhere.
    system, material = sent[1]
    assert "Body of a1" not in system["content"] and "Body of a1" in material["content"]
    assert "someone" not in material["content"]
    assert api("GET", f"/workspaces/{workspace.key}/today")[1]["reddit_posts"] == 2


def test_the_free_plan_looks_once(api, path, reddit, fake_web, look, user, workspace):
    workspace.subreddits.create(name="hiring")
    fake_web.ai(*picks((1, "yes")))
    look()
    status, body = look()
    assert status == 400 and "once" in body["detail"]
    assert "once" in api("GET", path)[1]["blocked"]
    # Another product, or deleting this one, doesn't give it back.
    other = user.workspaces.create(name="Other", reading="done")
    workspace.delete()
    assert api("POST", f"/workspaces/{other.key}/reddit/search")[0] == 400


def test_the_paid_plan_looks_once_a_day(api, path, reddit, fake_web, look, user, workspace):
    user.paid = True
    user.save()
    workspace.subreddits.create(name="hiring")
    fake_web.ai(*picks((1, "yes"), (2, "no")), *picks((1, "new")))
    look()
    kept = Post.objects.get(reddit_id="a1")
    api("PUT", f"{path}/posts/{kept.id}/reply", {"reply": "my own words"})
    assert look()[0] == 400
    Search.objects.update(created_at=timezone.now() - timedelta(hours=21))
    source.cache.clear()
    reddit.rows["hiring"].append(row("a3", "New one"))
    assert look()[0] == 200
    # Posts nobody answered make way, except the one they worked on.
    assert set(Post.objects.values_list("reddit_id", "reply")) == {("a1", "my own words"), ("a3", "new")}


def test_finding_nothing_costs_a_free_account_nothing_at_first(api, path, reddit, fake_web, look, workspace):
    workspace.subreddits.create(name="hiring")
    fake_web.ai(*[{"posts": []}] * 3)
    for _ in range(3):
        source.cache.clear()
        assert look()[0] == 200
    assert "Nothing worth answering" in api("GET", path)[1]["note"]
    status, body = look()
    assert status == 400 and "nothing that fits" in body["detail"]


def test_a_subreddit_is_paid_for_once(reddit, look, fake_web, workspace, stranger, django_capture_on_commit_callbacks):
    from apps.accounts.models import User

    User.objects.update(email_confirmed_at=timezone.now())
    other = User.objects.get(email="other@else.com").workspaces.create(name="Else", reading="done")
    for owner in (workspace, other):
        owner.subreddits.create(name="hiring")
    fake_web.ai(*picks((1, "yes")), *picks((1, "yes")))
    look()
    with django_capture_on_commit_callbacks(execute=True):
        stranger("POST", f"/workspaces/{other.key}/reddit/search")
    assert reddit.asked == ["hiring"]
    assert Post.objects.count() == 2


def test_a_task_handed_out_twice_pays_once(reddit, fake_web, user, workspace):
    workspace.subreddits.create(name="hiring")
    fake_web.ai(*picks((1, "yes")))
    search = Search.objects.create(user=user, workspace=workspace)
    search_reddit(search.id)
    source.cache.clear()
    search_reddit(search.id)
    assert len(reddit.asked) == 1


def test_there_is_a_limit_for_everyone_together(api, path, reddit, look, settings, workspace):
    settings.SUBREDDIT_READS_PER_DAY = 0
    workspace.subreddits.create(name="hiring")
    look()
    assert "enough of Reddit for today" in api("GET", path)[1]["note"]
    assert reddit.asked == []


@pytest.mark.parametrize(
    ("change", "says"),
    [({"rows": {"hiring": [{"_type": "subreddit", "_status": "private"}]}}, "private"),
     ({"status": "FAILED"}, "couldn't read")],
)  # fmt: skip
def test_a_failed_read_is_explained_without_naming_the_service(api, path, reddit, look, workspace, change, says):
    for name, value in change.items():
        setattr(reddit, name, value)
    workspace.subreddits.create(name="hiring")
    look()
    page = api("GET", path)[1]
    assert says in page["note"] and says in page["subreddits"][0]["problem"]
    assert "apify" not in json.dumps(page).lower()
    assert page["blocked"] == ""


def test_a_crash_ends_the_search(api, path, reddit, look, workspace, monkeypatch):
    workspace.subreddits.create(name="hiring")
    monkeypatch.setattr("apps.reddit.services.pick", lambda *_: 1 / 0)
    look()
    page = api("GET", path)[1]
    assert not page["looking"] and "went wrong" in page["note"]


def test_when_the_model_names_no_subreddits_they_can_try_again(api, path, reddit, fake_web, look):
    fake_web.ai("cut off", "cut off", {"subreddits": ["hiring"]}, *picks((1, "yes")))
    look()
    page = api("GET", path)[1]
    assert "Try again" in page["note"] and page["blocked"] == ""
    look()
    assert len(api("GET", path)[1]["posts"]) == 1


@pytest.mark.parametrize(
    ("reply", "kept"),
    [
        ("Run it with /usr/bin/python3 2>&1, or `head -5`", True),
        ("Then slice [1:]. Try 3 of them.", True),
        ("It made us 10x faster", False),
        ("43% do", False),
    ],
)
def test_names_with_digits_are_fine_but_made_up_figures_are_not(api, path, reddit, fake_web, look, reply, kept):
    fake_web.ai({"subreddits": ["hiring"]}, *picks((1, reply)), {"replies": []})
    look()
    assert api("GET", path)[1]["posts"][0]["reply"] == (reply if kept else "")


def test_posts_where_the_product_is_an_honest_answer_come_first(api, path, reddit, fake_web, look, workspace):
    workspace.subreddits.create(name="hiring")
    name = workspace.name
    fake_web.ai(*picks((1, "Ask for a small task"), (2, f"Try a real task. I make {name.lower()}, which does that.")))
    look()
    assert [(p["title"], p["mention"]) for p in api("GET", path)[1]["posts"]] == [
        ("Pricing help", True),
        ("How do you test developers before hiring?", False),
    ]


def test_a_used_up_free_search_says_so_before_the_unconfirmed_address(api, path, reddit, user):
    user.email_confirmed_at = None
    user.save()
    Search.objects.create(user=user, status="done", found=5)
    assert "once" in api("GET", path)[1]["blocked"]


def test_a_search_whose_worker_died_ends(api, path, reddit, user, workspace):
    Search.objects.create(user=user, workspace=workspace, status="looking")
    assert api("GET", path)[1]["looking"]
    Search.objects.update(created_at=timezone.now() - timedelta(minutes=11))
    page = api("GET", path)[1]
    assert not page["looking"] and page["blocked"] == ""


def test_what_cannot_be_answered_is_left_out(reddit):
    reddit.rows["hiring"] = [row("a1", stickied=True), row("a2", locked=True), row("a3", over_18=True), row("ok")]
    posts, cost = source.read("hiring")
    assert [p["reddit_id"] for p in posts] == ["ok"] and float(cost) == 0.03
    assert "author" not in posts[0]


def test_replies_with_links_or_made_up_numbers_are_dropped(api, path, reddit, fake_web, look, workspace):
    workspace.subreddits.create(name="hiring")
    bad = [{"id": 1, "reply": "see https://tests4hire.com"}, {"id": 2, "reply": "we cut hiring time by 43%"}]
    better = [{"id": 2, "reply": "Ask for a small task"}]
    fake_web.ai(picks((1, ""), (2, ""))[0], {"replies": bad}, {"replies": better})
    look()
    # Both were asked for once more.
    assert [(p["title"], p["reply"]) for p in api("GET", path)[1]["posts"]] == [
        ("Pricing help", "Ask for a small task"),
        ("How do you test developers before hiring?", ""),
    ]


def test_weak_matches_and_people_who_refuse_what_we_sell_are_left_out(api, path, reddit, fake_web, look, workspace):
    workspace.subreddits.create(name="hiring")
    reddit.rows["hiring"] = [row("a1"), row("a2", "No AI please"), row("a3", "Best of them"), row("a4", "Off topic")]
    rated = [
        {"id": 1, "fit": 3}, {"id": 2, "fit": 5, "clash": True}, {"id": 3, "fit": 5}, {"id": 4, "fit": 2},
        {"id": 9, "fit": 5}, {"id": "1", "fit": 5}, {"id": 4, "fit": "high"}, None,
    ]  # fmt: skip
    sent = fake_web.ai({"posts": rated}, {"replies": [{"id": 1, "reply": "first"}, {"id": 2, "reply": "second"}]})
    look()
    assert [(p["title"], p["reply"]) for p in api("GET", path)[1]["posts"]] == [
        ("Best of them", "first"),
        ("How do you test developers before hiring?", "second"),
    ]
    assert "No AI please" not in sent[1][1]["content"]


def test_without_ai_words_in_common_decide(api, path, reddit, look, settings, workspace):
    settings.OPENROUTER_API_KEY = ""
    workspace.keywords = ["developer", "hiring"]
    workspace.save()
    workspace.subreddits.create(name="hiring")
    look()
    assert [p["title"] for p in api("GET", path)[1]["posts"]] == ["How do you test developers before hiring?"]


def test_an_unconfirmed_address_is_fine_and_a_missing_key_waits(api, path, reddit, settings, user):
    user.email_confirmed_at = None
    user.save()
    assert api("GET", path)[1]["blocked"] == ""
    settings.APIFY_API_KEY = ""
    status, body = api("POST", f"{path}/search")
    assert status == 400 and "apify" not in body["detail"].lower()


def test_subreddits(api, path, user):
    add = f"{path}/subreddits"
    made = api("POST", add, {"subreddit": "https://www.reddit.com/r/SaaS/new", "rules": "No links"})[1]
    assert (made["name"], made["rules"]) == ("SaaS", "No links")
    assert api("PUT", f"{add}/{made['id']}", {"rules": "Fridays only"})[1]["rules"] == "Fridays only"
    assert api("POST", add, {"subreddit": "saas"})[0] == 400
    assert api("POST", add, {"subreddit": "not a name"})[0] == 400
    assert [api("POST", add, {"subreddit": n})[0] for n in ("r/one", "two", "three")] == [200, 200, 400]
    assert api("DELETE", f"{add}/{made['id']}")[0] == 200


@pytest.fixture
def post(workspace):
    return workspace.reddit_posts.create(
        reddit_id="a1", subreddit="hiring", title="How?", url="https://www.reddit.com/r/hiring/comments/a1/",
        posted_at=timezone.now(), reply="one", written_reply="one",
    )  # fmt: skip


def test_a_post_is_answered_or_skipped(api, path, post):
    one = f"{path}/posts/{post.id}"
    assert api("PUT", f"{one}/reply", {"reply": "two"})[1]["reply"] == "two"
    assert api("POST", one, {"status": "replied"})[1]["status"] == "replied"
    assert api("POST", one, {"status": "skipped", "reason": "too_old"})[0] == 200
    post.refresh_from_db()
    assert (post.reason, post.written_reply) == ("too_old", "one")
    assert api("GET", path)[1]["posts"] == []
    assert api("POST", one, {"status": "waiting"})[1]["status"] == "waiting"


def test_old_posts_are_forgotten_unless_answered(post, workspace):
    Post.objects.update(created_at=timezone.now() - timedelta(days=31), status="replied")
    forget_old_posts()
    assert Post.objects.exists()
    Post.objects.update(status="skipped")
    forget_old_posts()
    assert not Post.objects.exists()


def test_strangers_see_nothing(stranger, path, post):
    assert stranger("GET", path)[0] == 404
    assert stranger("POST", f"{path}/search")[0] == 404
    assert stranger("PUT", f"{path}/posts/{post.id}/reply", {"reply": "x"})[0] == 404


def test_a_long_reply_is_written_again(api, path, reddit, fake_web, look):
    first, long = picks((1, "word " * 41))
    sent = fake_web.ai({"subreddits": ["hiring"]}, first, long, picks((1, "Pay them for\n\na tiny real task."))[1])
    look()
    assert "two at most" in sent[2][0]["content"]
    assert [p["reply"] for p in api("GET", path)[1]["posts"]] == ["Pay them for a tiny real task."]


def test_replies_follow_the_length_and_the_instructions_they_chose(
    api, path, reddit, fake_web, look, workspace, stranger
):
    settings_path = f"/workspaces/{workspace.key}"
    style = {"reply_length": "detailed", "reply_instructions": " Name the free 16 week course. "}
    assert stranger("PATCH", settings_path, style)[0] == 404
    assert api("PATCH", settings_path, {"reply_length": "endless"})[0] == 422
    assert api("PATCH", settings_path, {"reply_instructions": "x" * 1001})[0] == 422
    status, saved = api("PATCH", settings_path, style)
    assert (status, saved["reply_length"], saved["reply_instructions"]) == (
        200, "detailed", "Name the free 16 week course.",
    )  # fmt: skip
    # Longer than a short one may be, with a figure that only their instructions have.
    reply = "Name the free 16 week course. " + "word " * 40 + "\n \n\nThen build something."
    sent = fake_web.ai({"subreddits": ["hiring"]}, *picks((1, reply)))
    look()
    rules, material = (message["content"] for message in sent[2])
    assert "two short paragraphs" in rules and "LENGTH" not in rules
    # Ours to follow, unlike what strangers wrote.
    assert "16 week" in rules and "16 week" not in material
    (post,) = api("GET", path)[1]["posts"]
    assert post["reply"].endswith("word\n\nThen build something.")
