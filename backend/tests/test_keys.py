"""People's own keys: what they do runs on their account with the service, and takes no credits."""

import json

from apps.accounts import usage
from apps.accounts.models import ApiKey
from config import ai

from .test_leads import ice, person  # noqa: F401
from .test_lookup import ask  # noqa: F401
from .test_x import confirmed, path, x  # noqa: F401

APIFY = "https://api.apify.com/v2/users/me"


def own(user, **keys):
    for service, value in keys.items():
        ApiKey.objects.create(user=user, service=service, value=value, ending=value[-4:])


def test_a_key_is_checked_saved_and_never_shown(api, fake_web, user):
    fake_web.add(APIFY, lambda r: "{}" if r.headers["Authorization"] == "Bearer apify_good_1234" else "", status=200)
    status, rows = api("PUT", "/keys/apify", {"value": " apify_good_1234 "})
    assert status == 200 and {"service": "apify", "ending": "1234"} in rows
    assert "apify_good" not in json.dumps(api("GET", "/keys")[1])
    assert len(rows) == len(ApiKey.Service.values) and user.api_keys.get().value == "apify_good_1234"
    # In the database it is not readable.
    assert (
        "apify_good"
        not in ApiKey.objects.values_list("value", flat=True).query.get_compiler("default").execute_sql("single")[0]
    )
    assert {"service": "apify", "ending": ""} in api("DELETE", "/keys/apify")[1]
    assert api("PUT", "/keys/outreach", {"value": "something"})[0] == 422


def test_a_key_the_service_refuses_is_not_saved(api, fake_web, user):
    fake_web.add(APIFY, "{}", status=401)
    status, answer = api("PUT", "/keys/apify", {"value": "apify_wrong"})
    assert status == 400 and answer["detail"] == "Apify didn't accept this key."
    assert api("PUT", "/keys/apify", {"value": "two words"})[0] == 400
    assert not user.api_keys.exists()


def test_with_their_icypeas_key_the_free_plan_looks_people_up(ask, ice, user, settings):  # noqa: F811
    ice.rows = [person(1)]
    assert "paid plans" in str(ask(("smile1.test", "Smile 1")))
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
