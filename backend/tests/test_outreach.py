from datetime import datetime, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.outreach.models import Person, QueueItem
from apps.outreach.rules import forget


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}"


@pytest.fixture
def item(workspace, shared):
    return QueueItem.objects.create(workspace=workspace, person=shared("hirely.test"), is_sample=True)


@pytest.fixture
def act(api, path):
    return lambda item, action, **more: api("POST", f"{path}/outreach/{item.id}/outcome", {"action": action, **more})


def test_a_shared_address_is_hidden_until_paid(api, path, item, user, act):
    row = api("GET", f"{path}/today")[1]["items"][0]
    assert (row["email"], row["email_hidden"], row["source_url"]) == ("a****@hirely.test", True, "")
    assert "anna@" not in str(api("GET", f"{path}/outreach")[1])
    assert act(item, "sent")[0] == 400
    user.paid = True
    user.save()
    assert api("GET", f"{path}/today")[1]["items"][0]["email"] == "anna@hirely.test"


def test_the_first_email_shows_its_address(api, path, item):
    QueueItem.objects.update(is_first=True, body="Hi")
    assert api("GET", f"{path}/today")[1]["items"][0]["email"] == "anna@hirely.test"


def test_sent_replied_not_interested_and_back(api, path, item, act, workspace):
    QueueItem.objects.update(is_first=True)
    assert act(item, "replied")[0] == 400
    assert act(item, "sent")[1]["status"] == "sent"
    assert act(item, "sent")[0] == 400
    assert act(item, "replied")[1]["status"] == "replied"
    today = api("GET", f"{path}/today")[1]
    assert (today["sent_this_week"], today["replied_this_week"], today["items"]) == (1, 1, [])
    assert act(item, "not_interested")[1]["status"] == "not_interested"
    assert api("GET", f"{path}/do-not-contact")[1][0]["value"] == "anna@hirely.test"
    assert act(item, "undo")[1]["status"] == "replied"
    assert api("GET", f"{path}/do-not-contact")[1] == []
    assert act(item, "undo")[0] == 400


def test_skip_keeps_the_reason(item, act):
    assert act(item, "skip", reason="wrong_person")[1]["status"] == "skipped"
    assert item.outcomes.get().reason == "wrong_person"
    assert act(item, "undo")[1]["status"] == "waiting"


def test_later_hides_it_until_tomorrow_and_works_once(api, path, item, act):
    assert act(item, "later")[1]["can_postpone"] is False
    assert api("GET", f"{path}/today")[1]["items"] == []
    QueueItem.objects.update(later_until=timezone.now() - timedelta(minutes=1))
    assert len(api("GET", f"{path}/today")[1]["items"]) == 1
    assert act(item, "later")[0] == 400


def test_a_written_draft_comes_first_and_the_original_is_kept(api, path, item, workspace, shared):
    QueueItem.objects.update(written_body="Before", score=1)
    QueueItem.objects.create(workspace=workspace, person=shared("b.test"), score=99)
    draft = {"subject": " Tea ", "body": "After", "follow_up": ""}
    assert api("PUT", f"{path}/outreach/{item.id}/draft", draft)[1]["subject"] == "Tea"
    assert api("GET", f"{path}/today")[1]["items"][0]["id"] == item.id
    item.refresh_from_db()
    assert (item.body, item.written_body) == ("After", "Before")


def add(api, path, capture, **body):
    with capture(execute=True):
        return api("POST", f"{path}/outreach", body)


def test_adding_a_website_finds_the_address(api, path, fake_web, django_capture_on_commit_callbacks):
    fake_web.add("https://shop.test/", '<title>Shop</title><a href="mailto:hi@shop.test">x</a>')
    fake_web.mail()
    status, row = add(api, path, django_capture_on_commit_callbacks, website="https://shop.test/x")
    assert (status, row["status"]) == (200, "finding")
    row = api("GET", f"{path}/outreach")[1]["items"][0]
    assert (row["status"], row["email"], row["email_hidden"]) == ("waiting", "hi@shop.test", False)
    assert add(api, path, django_capture_on_commit_callbacks, website="shop.test")[0] == 400


def test_the_paid_plan_checks_likely_addresses(api, path, user, settings, fake_web, django_capture_on_commit_callbacks):
    settings.REOON_API_KEY = "our-key"
    fake_web.add("https://shop.test/", "<p>Built by Jane Doe</p>")
    fake_web.mail()
    fake_web.reoon("valid")
    add(api, path, django_capture_on_commit_callbacks, website="shop.test")
    row = api("GET", f"{path}/outreach")[1]["items"][0]
    assert row["status"] == "no_email" and "paid plan" in row["note"] and not fake_web.called("reoon")
    user.paid = True
    user.save()
    with django_capture_on_commit_callbacks(execute=True):
        assert api("POST", f"{path}/outreach/{row['id']}/find")[0] == 200
    row = api("GET", f"{path}/outreach")[1]["items"][0]
    assert (row["email"], row["email_status"]) == ("jane@shop.test", "checked")


def test_what_you_add_stays_yours(api, path, django_capture_on_commit_callbacks):
    row = add(api, path, django_capture_on_commit_callbacks, website="shop.test", email="Jo@shop.com", name="Jo")[1]
    assert (row["status"], row["email"]) == ("waiting", "jo@shop.com")
    assert Person.objects.get().workspace is not None


def test_nobody_on_the_do_not_contact_list_gets_in(api, path, item, django_capture_on_commit_callbacks):
    assert api("POST", f"{path}/do-not-contact", {"value": "https://hirely.test/"})[1]["value"] == "hirely.test"
    assert api("POST", f"{path}/do-not-contact", {"value": "nonsense"})[0] == 400
    item.refresh_from_db()
    assert item.status == "skipped"
    status, _ = add(api, path, django_capture_on_commit_callbacks, website="hirely.test", email="b@other.com")
    assert status == 400


def test_an_address_found_later_is_checked_against_the_list(
    api, path, fake_web, django_capture_on_commit_callbacks, workspace
):
    api("POST", f"{path}/do-not-contact", {"value": "hi@shop.test"})
    fake_web.add("https://shop.test/", '<a href="mailto:hi@shop.test">x</a>')
    fake_web.mail()
    add(api, path, django_capture_on_commit_callbacks, website="shop.test")
    assert workspace.items.get().status == "skipped"
    assert Person.objects.get().email == ""


def test_lookups_have_a_daily_limit(api, path, settings, django_capture_on_commit_callbacks):
    settings.FINDS_PER_DAY = 1
    add(api, path, django_capture_on_commit_callbacks, website="one.test")
    assert add(api, path, django_capture_on_commit_callbacks, website="two.test")[0] == 429


def test_the_footer_carries_the_address(api, path, workspace):
    api("PATCH", path, {"postal_address": "1 Road, Pune"})
    assert api("GET", f"{path}/today")[1]["footer"].startswith("1 Road, Pune\nNot relevant?")


def test_import_takes_only_people_with_an_address_and_a_source(db, tmp_path):
    file = tmp_path / "people.csv"
    file.write_text(
        "company,website,about,email,source_url\n"
        "Shop,https://shop.test,Tea,hi@shop.test,https://shop.test/contact\n"
        "Bad,https://bad.test,Tea,not-an-email,https://bad.test\n"
        "NoSource,https://no.test,Tea,hi@no.test,\n"
        "Gone,https://gone.test,Tea,hi@gone.test,https://gone.test\n"
    )
    forget("gone.test")
    call_command("import_people", str(file))
    call_command("import_people", str(file))
    assert Person.objects.get().company == "Shop"


@pytest.fixture
def sent(item, act):
    """Sent, and due for a follow-up now."""
    QueueItem.objects.update(is_first=True, subject="Hello", body="Hi", follow_up="Second")
    assert act(item, "sent")[0] == 200
    QueueItem.objects.update(follow_up_at=timezone.now())
    return item


def days_left(row):
    return round((datetime.fromisoformat(row["follow_up_on"]) - timezone.now()).total_seconds() / 86400)


def test_no_answer_brings_them_back_twice_then_never(api, path, item, act):
    QueueItem.objects.update(is_first=True, body="Hi", follow_up="Second")
    row = act(item, "sent")[1]
    assert (days_left(row), row["follow_up_due"]) == (4, False)
    assert api("GET", f"{path}/today")[1]["items"] == []
    assert act(item, "followed_up")[1]["follow_up_on"] is not None

    QueueItem.objects.update(follow_up_at=timezone.now(), follow_up="Third")
    row = act(item, "followed_up")[1]
    assert (row["status"], row["follow_up_on"], row["followed_up"]) == ("sent", None, ["Second", "Third"])
    assert act(item, "followed_up")[0] == 400


def test_a_due_follow_up_comes_first_today(api, path, sent, workspace, shared):
    QueueItem.objects.create(workspace=workspace, person=shared("other.test"), body="New", score=99)
    today = api("GET", f"{path}/today")[1]
    assert [row["id"] for row in today["items"]][0] == sent.id
    assert (today["follow_ups"], today["items"][0]["follow_up_due"]) == (1, True)
    page = api("GET", f"{path}/outreach?view=follow_up")[1]
    assert ([row["id"] for row in page["items"]], page["counts"]["follow_up"]) == ([sent.id], 1)


def test_a_follow_up_can_be_taken_back(act, sent):
    row = act(sent, "followed_up")[1]
    assert (days_left(row), row["follow_up"]) == (7, "")
    row = act(sent, "undo")[1]
    assert (row["follow_up"], row["follow_up_due"], row["followed_up"]) == ("Second", True, [])
    assert act(sent, "followed_up")[1]["followed_up"] == ["Second"]


@pytest.mark.parametrize("action", ["replied", "not_interested", "stop"])
def test_nobody_is_followed_up_after_that(api, path, act, sent, action):
    assert act(sent, action)[0] == 200
    assert api("GET", f"{path}/today")[1]["follow_ups"] == 0
    assert act(sent, "undo")[1]["follow_up_due"]


def test_a_blocked_company_is_not_followed_up(api, path, sent):
    assert api("POST", f"{path}/do-not-contact", {"value": "hirely.test"})[0] == 200
    assert api("GET", f"{path}/today")[1]["items"] == []


def test_later_moves_a_follow_up_to_tomorrow(api, path, act, sent):
    assert act(sent, "later")[1]["status"] == "sent"
    assert api("GET", f"{path}/today")[1]["follow_ups"] == 0
    assert act(sent, "undo")[1]["follow_up_due"]


def test_what_was_sent_cannot_be_rewritten(api, path, sent):
    body = {"subject": "New", "body": "New", "follow_up": "Better"}
    row = api("PUT", f"{path}/outreach/{sent.id}/draft", body)[1]
    assert (row["subject"], row["body"], row["follow_up"]) == ("Hello", "Hi", "Better")


def test_who_answered_stays_in_the_sent_list(api, workspace, shared):
    for n, status in enumerate(["sent", "replied"]):
        QueueItem.objects.create(workspace=workspace, person=shared(f"firm{n}.com"), status=status)
    page = api("GET", f"/workspaces/{workspace.key}/outreach?view=sent")[1]
    assert {item["status"] for item in page["items"]} == {"sent", "replied"}
    assert page["counts"]["sent"] == 2 and "replied" not in page["counts"]


def test_an_answer_has_a_kind_and_a_draft_to_send_back(api, path, item, act):
    QueueItem.objects.update(is_first=True)
    assert api("PUT", f"{path}/outreach/{item.id}/answer", {"answer": "Sure"})[0] == 400
    act(item, "sent")
    assert act(item, "replied", kind="question")[1]["reply_kind"] == "question"
    assert (
        api("PUT", f"{path}/outreach/{item.id}/answer", {"answer": " Yes, it does. "})[1]["answer"] == "Yes, it does."
    )
    assert act(item, "replied", kind="nonsense")[0] == 422
    # Taking it back forgets what kind it was.
    assert act(item, "undo")[1]["reply_kind"] == ""


def test_a_meeting_ends_the_funnel_and_can_be_taken_back(api, path, item, act, workspace, shared):
    QueueItem.objects.update(is_first=True)
    QueueItem.objects.create(workspace=workspace, person=shared("other.test"))
    assert act(item, "meeting")[0] == 400
    act(item, "sent")
    row = act(item, "meeting")[1]
    assert row["status"] == "replied" and row["meeting_at"] and row["follow_up_on"] is None
    assert act(item, "meeting")[0] == 400
    today = api("GET", f"{path}/today")[1]
    assert today["funnel"] == {"found": 2, "emails": 2, "sent": 1, "replied": 1, "meetings": 1}
    assert len(today["days"]) == 14 and today["days"][-1] == {
        "day": timezone.now().date().isoformat(), "sent": 1, "replied": 0,
    }  # fmt: skip
    row = act(item, "undo")[1]
    assert (row["status"], row["meeting_at"]) == ("sent", None) and row["follow_up_on"]
    assert api("GET", f"{path}/today")[1]["funnel"]["meetings"] == 0


@pytest.mark.parametrize(
    "body, says",
    [
        ("Hi {{first_name}}, a word about hiring.", "{{first_name}}"),
        ("Hi [Name], a word about hiring.", "[Name]"),
        ("See https://a.test and www.b.test", "more than one link"),
        ("word " * 251, "252 words"),
    ],
)
def test_a_draft_that_would_embarrass_them_says_why(api, path, item, body, says):
    QueueItem.objects.update(is_first=True, subject="Hiring", body=body)
    assert says in api("GET", f"{path}/today")[1]["items"][0]["problems"][0]


def test_an_ordinary_draft_has_no_problems(api, path, item):
    body = "Hi Anna,\n\nI saw you're hiring 3 engineers [1]. We test them: https://tests4hire.com\n\nSam"
    QueueItem.objects.update(is_first=True, subject="Hiring", body=body)
    assert api("GET", f"{path}/today")[1]["items"][0]["problems"] == []


def test_the_list_can_be_taken_out_as_a_file(api, path, item, act, anyone):
    QueueItem.objects.update(is_first=True, reason="=cmd|' /C calc'!A0")
    act(item, "sent")
    act(item, "replied", kind="interested")
    response = api.client.get(f"/api{path}/outreach/export")
    lines = response.content.decode("utf-8-sig").splitlines()
    assert response["Content-Type"].startswith("text/csv") and "people.csv" in response["Content-Disposition"]
    assert lines[0].startswith("Name,Role,Company,Website,Email")
    assert "anna@hirely.test" in lines[1] and "Replied,Interested" in lines[1]
    # A spreadsheet must not run what a stranger wrote.
    assert "'=cmd" in lines[1]
    assert anyone.client.get(f"/api{path}/outreach/export").status_code in (401, 404)
