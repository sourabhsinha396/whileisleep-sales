import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.videos.models import Channel, Idea, Topic, Video
from apps.videos.tasks import forget_old_videos
from apps.videos.youtube import YouTube, YouTubeError

ID = "UC" + "a" * 22


class FakeYouTube:
    """One channel. `long` and `short` are lists of (views, days since it was published)."""

    def __init__(self, web, long=(), short=()):
        self.keys, self.asked, self.error = set(), [], None
        self.lists = {"UULF": list(long), "UUSH": list(short)}
        for path in ("channels", "videos", "playlistItems", "search"):
            web.add(f"https://www.googleapis.com/youtube/v3/{path}", self.answer(path))

    def answer(self, path):
        def run(request):
            self.keys.add(request.headers["X-Goog-Api-Key"])
            self.asked.append((path, dict(request.url.params)))
            return json.dumps(getattr(self, path)(request.url.params))

        return run

    def channels(self, params):
        if params.get("id", ID) != ID or params.get("forHandle", "@tea") != "@tea":
            return {}
        about = {"title": "Tea Time", "customUrl": "@tea", "thumbnails": {"default": {"url": "https://yt3.test/a"}}}
        return {
            "items": [
                {
                    "id": ID,
                    "snippet": about,
                    "statistics": {"subscriberCount": "900", "viewCount": "18000", "videoCount": "9"},
                }
            ]
        }

    def search(self, params):
        found = [f"UULF{i}" for i in range(len(self.lists["UULF"]))] + [
            f"UUSH{i}" for i in range(len(self.lists["UUSH"]))
        ]
        return {"items": [{"id": {"videoId": video_id}} for video_id in found]}

    def playlistItems(self, params):
        kind = params["playlistId"][:4]
        return {"items": [{"contentDetails": {"videoId": f"{kind}{i}"}} for i in range(len(self.lists[kind]))]}

    def videos(self, params):
        rows = []
        for video_id in params["id"].split(","):
            if video_id == "abcdefghijk":
                rows.append({"id": video_id, "snippet": {"channelId": ID}})
                continue
            views, days = self.lists[video_id[:4]][int(video_id[4:])]
            when = (timezone.now() - timedelta(days=days)).isoformat()
            about = {"title": f"Video {video_id}", "publishedAt": when, "thumbnails": {}, "channelId": ID}
            length = {"duration": "PT45S" if video_id.startswith("UUSH") else "PT12M"}
            rows.append(
                {"id": video_id, "snippet": about, "statistics": {"viewCount": str(views)}, "contentDetails": length}
            )
        return {"items": rows}


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}/youtube"


@pytest.fixture
def paid(user, settings):
    settings.YOUTUBE_API_KEY = "our-key"
    user.paid = True
    user.save()


@pytest.fixture
def tea(fake_web, paid):
    # Usually about 1,000 views. One got 12,000, and one from yesterday is still growing.
    return FakeYouTube(fake_web, long=[(1000, 30)] * 6 + [(12000, 20), (40, 1)], short=[(50000, 9)] * 6)


@pytest.fixture
def watched(api, path, tea):
    assert api("POST", f"{path}/channels", {"channel": "https://www.youtube.com/@tea"})[0] == 200
    return Channel.objects.get()


def test_finding_more_is_part_of_the_paid_plan(api, path, tea, user, settings):
    user.paid = False
    user.save()
    page = api("GET", path)[1]
    assert (page["paid"], page["month"], page["videos"]) == (False, None, [])
    for what in ({"topic": "tea for teams"}, {"channel": "@tea"}):
        status, body = api("POST", f"{path}/{next(iter(what))}s", what)
        assert status == 400 and "paid plan" in body["detail"]
    assert tea.asked == []
    user.paid = True
    user.save()
    settings.YOUTUBE_API_KEY = ""
    assert api("GET", path)[1]["paid"]
    assert "right now" in api("POST", f"{path}/channels", {"channel": "@tea"})[1]["detail"]


def test_a_channel_shows_the_videos_that_stood_out(api, path, watched, tea):
    page = api("GET", path)[1]
    assert (page["channels"][0]["title"], page["channels"][0]["outliers"]) == ("Tea Time", 1)
    (video,) = page["videos"]
    # Shorts have their own usual, so 50,000 views on each of them is nothing special.
    assert (video["views"], video["usual_views"], video["times_usual"]) == (12000, 1000, 12)
    assert video["url"] == "https://www.youtube.com/watch?v=UULF6"
    assert tea.keys == {"our-key"}
    assert len(tea.asked) == 5
    assert "our-key" not in str(tea.asked)


@pytest.mark.parametrize(
    "text",
    ["@tea", "tea", "youtube.com/@tea/videos", ID, f"https://www.youtube.com/channel/{ID}",
     "https://youtu.be/abcdefghijk", "https://www.youtube.com/watch?v=abcdefghijk&t=3"],
)  # fmt: skip
def test_what_can_be_pasted(tea, text):
    assert YouTube("k").find(text)["id"] == ID


@pytest.mark.parametrize("text", ["@nobody", "https://vimeo.com/x", "two words"])
def test_what_cannot_be_found(tea, text):
    with pytest.raises(YouTubeError, match="couldn't find"):
        YouTube("k").find(text)


def test_too_few_videos_say_nothing(api, path, fake_web, paid):
    FakeYouTube(fake_web, long=[(1000, 30)] * 4 + [(90000, 20)])
    assert api("POST", f"{path}/channels", {"channel": "@tea"})[0] == 200
    assert api("GET", path)[1]["videos"] == []
    assert Video.objects.filter(usual_views=None).count() == 5


def test_a_channel_is_added_once(api, path, watched):
    status, body = api("POST", f"{path}/channels", {"channel": "@tea"})
    assert status == 400 and "already" in body["detail"]


@pytest.mark.parametrize(
    ("status", "reason", "says"), [(403, "quotaExceeded", "tomorrow"), (400, "badRequest", "right now")]
)
def test_what_youtube_refuses_is_explained(api, path, fake_web, paid, status, reason, says):
    error = {"error": {"errors": [{"reason": reason}]}}
    fake_web.add("https://www.googleapis.com/youtube/v3/channels", json=error, status=status)
    answer = api("POST", f"{path}/channels", {"channel": "@tea"})
    assert answer[0] == 400 and says in answer[1]["detail"]
    assert not Channel.objects.exists()


def test_our_own_key_has_a_daily_limit(api, path, paid, settings, fake_web):
    settings.YOUTUBE_CALLS_PER_DAY = 3
    FakeYouTube(fake_web, long=[(1000, 30)] * 6)
    status, body = api("POST", f"{path}/channels", {"channel": "@tea"})
    assert status == 400 and "tomorrow" in body["detail"]


@pytest.fixture
def searched(api, path, tea):
    tea.lists["UUSH"].append((400000, 30))
    assert api("POST", f"{path}/topics", {"topic": " tea  for teams "}) == (
        200,
        {"id": Topic.objects.get().id, "outliers": 2},
    )
    return Topic.objects.get()


def test_a_topic_searches_all_of_youtube(api, path, searched, tea):
    page = api("GET", path)[1]
    assert (page["topics"][0]["text"], page["topics"][0]["outliers"]) == ("tea for teams", 2)
    # Each against its own channel's usual, long videos and Shorts apart.
    assert [(v["times_usual"], v["is_short"]) for v in page["videos"]] == [(12, False), (8, True)]
    assert {v["topic_id"] for v in page["videos"]} == {searched.id}
    # Its channel isn't one they chose to watch.
    assert page["channels"] == []
    (params,) = [params for name, params in tea.asked if name == "search"]
    assert params["q"] == "tea for teams"
    assert api("POST", f"{path}/topics", {"topic": "Tea for Teams"})[0] == 400
    assert api("DELETE", f"{path}/topics/{searched.id}")[0] == 200
    assert api("GET", path)[1]["videos"] == []


def test_a_short_clip_on_a_channel_without_shorts_is_an_ordinary_video(api, path, tea):
    tea.lists["UUSH"] = []
    videos = tea.videos
    tea.videos = lambda params: {
        "items": [{**row, "contentDetails": {"duration": "PT1M30S"}} for row in videos(params)["items"]]
    }
    assert api("POST", f"{path}/topics", {"topic": "tea for teams"})[1]["outliers"] == 1
    assert not Video.objects.get().is_short


def test_topics_are_suggested_from_the_product(api, path, workspace):
    workspace.audiences.create(name="Hiring managers")
    assert api("GET", path)[1]["suggested_topics"] == ["Hiring managers"]
    workspace.video_topics = ["how to hire developers", "coding interviews"]
    workspace.save()
    workspace.topics.create(text="Coding interviews", read_at=timezone.now())
    assert api("GET", path)[1]["suggested_topics"] == ["how to hire developers"]


def test_a_found_channel_can_still_be_watched(api, path, searched):
    assert api("POST", f"{path}/channels", {"channel": "@tea"})[0] == 200
    page = api("GET", path)[1]
    assert (len(page["channels"]), len(page["videos"])) == (1, 2)


@pytest.fixture
def come_back(api, path, django_capture_on_commit_callbacks):
    """Opens the page after some days away."""

    def run(days):
        when = timezone.now() - timedelta(days=days)
        for kind in (Channel, Topic, Video):
            kind.objects.update(read_at=when)
        with django_capture_on_commit_callbacks(execute=True):
            return api("GET", path)[1]

    return run


def test_nothing_that_costs_money_is_scheduled(settings):
    assert {job["task"].split(".")[-1] for job in settings.CELERY_BEAT_SCHEDULE.values()} == {
        "forget_old_videos",
        "forget_old_posts",
        "forget_old_x_posts",
        # Free, with the customer's own account.
        "send_due",
        # Free too: asks Dodo.
        "check_payments",
    }


def test_channels_are_read_again_when_they_come_back_after_a_week(watched, tea, come_back):
    come_back(6)
    assert len(tea.asked) == 5
    old = Video.objects.get(youtube_id="UULF6").pk
    tea.lists["UULF"][6] = (30000, 28)
    tea.lists["UUSH"] = []
    # There is something to look at meanwhile.
    assert not come_back(8)["finding"]
    assert Video.objects.get(pk=old).times_usual == 30
    assert not Video.objects.filter(is_short=True).exists()


def test_a_topic_keeps_what_it_found_before(searched, tea, find_new):
    tea.lists["UULF"][7] = (9000, 3)
    Topic.objects.update(read_at=timezone.now() - timedelta(days=2))
    find_new()
    assert set(Video.objects.values_list("youtube_id", flat=True)) == {"UULF6", "UULF7", "UUSH6"}


def test_after_a_month_away_it_starts_over(api, path, watched, come_back, tea):
    Video.objects.update(read_at=timezone.now() - timedelta(days=30))
    forget_old_videos()
    assert not Video.objects.exists()
    assert come_back(40)["finding"]
    page = api("GET", path)[1]
    assert not page["finding"] and len(page["videos"]) == 1


def test_a_failed_refresh_says_why_and_waits(watched, tea, come_back, fake_web):
    fake_web.add("https://www.googleapis.com/youtube/v3/channels", json={}, status=400)
    asked = len(tea.asked)
    come_back(8)
    assert "right now" in Channel.objects.get().problem
    Channel.objects.update(problem="")
    come_back(8)
    assert Channel.objects.get().problem == "" and len(tea.asked) == asked


def test_a_free_account_is_not_read_again(watched, tea, come_back, user):
    user.paid = False
    user.save()
    asked = len(tea.asked)
    come_back(8)
    assert Channel.objects.get().problem == "" and len(tea.asked) == asked


@pytest.fixture
def find_new(api, path, django_capture_on_commit_callbacks):
    def run():
        with django_capture_on_commit_callbacks(execute=True):
            return api("POST", f"{path}/refresh")

    return run


def test_a_click_searches_another_topic_that_fits(api, path, tea, find_new, workspace):
    workspace.video_topics = ["tea for teams", "tea for one"]
    workspace.save()
    for _ in range(2):
        assert find_new()[0] == 200
    page = api("GET", path)[1]
    assert [t["text"] for t in page["topics"]] == ["tea for teams", "tea for one"]
    assert not page["refreshing"] and page["note"] == ""
    # Everything was searched today.
    status, body = find_new()
    assert status == 400 and "tomorrow" in body["detail"]
    Topic.objects.update(read_at=timezone.now() - timedelta(days=2))
    asked = len(tea.asked)
    assert find_new()[0] == 200
    assert len(tea.asked) > asked


def test_what_did_not_fit_stays_away(searched, find_new):
    Video.objects.update(hidden=True)
    Topic.objects.update(read_at=timezone.now() - timedelta(days=2))
    find_new()
    assert not Video.objects.filter(hidden=False).exists()


def test_a_click_twice_or_on_the_free_plan(api, path, tea, user, find_new, workspace):
    workspace.video_topics = ["tea for teams"]
    workspace.save()
    api("POST", f"{path}/refresh")
    assert api("GET", path)[1]["refreshing"]
    # The second click waits for the first.
    assert find_new()[0] == 200 and tea.asked == []
    user.paid = False
    user.save()
    status, body = find_new()
    assert status == 400 and "paid plan" in body["detail"]


def test_an_idea_from_start_to_finish(api, path, watched, workspace):
    video = Video.objects.get(youtube_id="UULF6")
    body = {"title": "Why teams stop testing", "hook": "Show the bill", "videos": [video.id]}
    idea = api("POST", f"{path}/ideas", body)[1]
    assert (idea["status"], idea["videos"][0]["id"]) == ("waiting", video.id)
    assert api("POST", f"{path}/ideas", body)[0] == 400
    assert api("GET", f"/workspaces/{workspace.key}/today")[1]["ideas"] == 1

    def move(**fields):
        return api("POST", f"{path}/ideas/{idea['id']}", fields)

    assert move(status="making")[1]["status"] == "making"
    assert move(status="made", link="javascript:alert(1)")[0] == 422
    assert move(status="made", link="https://youtu.be/x")[1]["link"] == "https://youtu.be/x"
    assert move(status="skipped", reason="off_topic")[0] == 200
    assert (Idea.objects.get().reason, Idea.objects.get().link) == ("off_topic", "")
    assert api("GET", path)[1]["ideas"] == []
    # The idea outlives the channel it came from.
    assert api("DELETE", f"{path}/channels/{watched.id}")[0] == 200
    assert Idea.objects.exists()


def test_everything_is_private(api, stranger, path, watched, workspace, user):
    assert stranger("GET", path)[0] == 404
    assert stranger("DELETE", f"{path}/channels/{watched.id}")[0] == 404
    other = user.workspaces.create(name="Other", reading="done")
    body = {"title": "Mine", "videos": [Video.objects.first().id]}
    assert api("POST", f"/workspaces/{other.key}/youtube/ideas", body)[0] == 400
