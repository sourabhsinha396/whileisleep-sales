"""People's own keys: what they do runs on their account with the service, and takes no credits."""

import json

import pytest

from apps.accounts import keys, usage
from apps.accounts.models import ApiKey
from apps.outreach import finder, icypeas
from apps.reddit import source
from apps.videos.youtube import YouTube, YouTubeError
from apps.x.client import X, XError
from config import ai

from .test_leads import ice, person  # noqa: F401
from .test_lookup import ask  # noqa: F401
from .test_x import confirmed, path, x  # noqa: F401

APIFY = "https://api.apify.com/v2/users/me"


def own(user, **values):
    for service, value in values.items():
        ApiKey.objects.create(user=user, service=service, value=value, ending=value[-4:])


def test_a_key_is_checked_saved_and_never_shown(api, fake_web, user):
    fake_web.add(APIFY, lambda r: "{}" if r.headers["Authorization"] == "Bearer apify_good_1234" else "", status=200)
    status, rows = api("PUT", "/keys/apify", {"value": " apify_good_1234 "})
    assert status == 200
    assert {"service": "apify", "ending": "1234", "daily_limit": 20, "used_today": 0} in rows
    assert "apify_good" not in json.dumps(api("GET", "/keys")[1])
    assert len(rows) == len(ApiKey.Service.values) and user.api_keys.get().value == "apify_good_1234"
    # In the database it is not readable.
    assert (
        "apify_good"
        not in ApiKey.objects.values_list("value", flat=True).query.get_compiler("default").execute_sql("single")[0]
    )
    assert not any(row["ending"] for row in api("DELETE", "/keys/apify")[1])
    assert api("PUT", "/keys/outreach", {"value": "something"})[0] == 422


def test_a_key_the_service_refuses_is_not_saved(api, fake_web, user):
    fake_web.add(APIFY, "{}", status=401)
    status, answer = api("PUT", "/keys/apify", {"value": "apify_wrong"})
    assert status == 400 and answer["detail"] == "Apify didn't accept this key."
    assert api("PUT", "/keys/apify", {"value": "two words"})[0] == 400
    assert not user.api_keys.exists()


def test_with_their_icypeas_key_the_free_plan_looks_people_up(ask, ice, user, settings):  # noqa: F811
    ice.rows = [person(1)]
    assert "paid plan" in str(ask(("smile1.test", "Smile 1")))
    own(user, icypeas="ice")
    # Ours is gone, so it can only be theirs.
    settings.ICYPEAS_API_KEY = ""
    answer = ask(("smile1.test", "Smile 1"))
    assert answer["companies"][0]["people"][0]["name"] == "Bea Lund"
    assert usage.used(user) == 0


def test_x_on_the_free_plan_needs_their_ai_key_too(api, path, x, user, confirmed, fake_web):  # noqa: F811
    own(user, x="mine")
    assert api("POST", f"{path}/topics", {"topic": "tea"})[1]["found"] == 5
    # Their one free look, on our token: we would pay for the AI.
    assert x.keys == {"Bearer our-token"}
    status, answer = api("POST", f"{path}/topics", {"topic": "coffee"})
    assert status == 400 and "Add your OpenRouter key" in answer["detail"]

    own(user, openrouter="sk-or-theirs")
    asked = []

    def model(request):
        asked.append(request.headers["Authorization"])
        return json.dumps({"choices": [{"message": {"content": '{"posts": [1, 2]}'}}]})

    fake_web.add(ai.URL, model)
    x.rows = [("21", 500, 1), ("22", 400, 1), ("23", 300, 1)]
    client = type(api)(type(user).objects.get(pk=user.pk))
    assert client("POST", f"{path}/topics", {"topic": "coffee"})[1]["found"] == 2
    assert "Bearer mine" in x.keys and asked == ["Bearer sk-or-theirs"]
    assert usage.used(user) == 0
    # As on a paid plan: accounts too.
    assert client("POST", f"{path}/accounts", {"account": "@teaman"})[0] == 200


def test_a_paid_account_with_its_own_key_keeps_its_credits(user, settings):
    user.paid = True
    user.save()
    own(user, x="mine")
    assert usage.spend(user, usage.Kind.X, 5) and usage.used(user) == 0
    assert usage.spend(user, usage.Kind.REDDIT, 5) and usage.used(user) == 5
    # Checking an address is Reoon's, not Icypeas'.
    own(user, reoon="theirs")
    user.__dict__.pop("_own_keys")
    assert usage.spend(user, usage.Kind.EMAILS, 1, "reoon") and usage.used(user) == 5
    assert usage.spend(user, usage.Kind.EMAILS, 1) and usage.used(user) == 6


def test_a_key_makes_no_more_requests_than_they_allow(api, user, fake_web, connected):
    assert api("PATCH", "/keys/reoon", {"daily_limit": 5})[0] == 404
    own(user, reoon="theirs")
    assert set(keys.REQUESTS_PER_DAY) == set(ApiKey.Service)
    assert api("PATCH", "/keys/reoon", {"daily_limit": 0})[0] == 422
    assert api("PATCH", "/keys/reoon", {"daily_limit": 2})[0] == 200
    fake_web.reoon("safe", "safe", "safe")
    key = keys.own(type(user).objects.get(pk=user.pk), "reoon")
    for _ in range(2):
        # Asking for the balance is free, so it isn't counted.
        finder.reoon("check-account-balance", key)
        finder.reoon("verify", key, email="a@b.com")
    with pytest.raises(finder.ReoonError, match="2 requests with your Reoon key today"):
        finder.reoon("verify", key, email="a@b.com")
    assert len(fake_web.called("/verify")) == 2
    assert {"service": "reoon", "ending": "eirs", "daily_limit": 2, "used_today": 2} in api("GET", "/keys")[1]
    assert connected.call("get_credits")["own_keys_requests_left_today"] == {"reoon": 0}
    # Ours isn't theirs to limit.
    finder.reoon("verify", "ours", email="a@b.com")


@pytest.mark.parametrize(
    "service, call, error",
    [
        ("icypeas", lambda key: icypeas.people({}, 1, key), icypeas.IcypeasError),
        ("icypeas", lambda key: icypeas.email_of("Al", "Ek", "b.com", key=key), icypeas.IcypeasError),
        ("x", lambda key: X(key).search("tea", 10), XError),
        ("youtube", lambda key: YouTube(key).find("@tea"), YouTubeError),
        ("apify", lambda key: source.read("tea", key), source.ReadError),
    ],
)
def test_every_service_stops_at_the_limit(user, fake_web, service, call, error):
    ApiKey.objects.create(user=user, service=service, value="theirs", ending="eirs", daily_limit=1)
    key = keys.own(user, service)
    keys.count(key)
    with pytest.raises(error, match="which is your limit"):
        call(key)
    assert not fake_web.calls


def test_the_ai_stops_at_the_limit_too(user, fake_web):
    ApiKey.objects.create(user=user, service="openrouter", value="theirs", ending="eirs", daily_limit=1)
    sent = fake_web.ai({"ok": 1})
    assert ai.ask_json("a", "b", by=user) == {"ok": 1}
    assert ai.ask_json("a", "b", by=user) is None and len(sent) == 1
