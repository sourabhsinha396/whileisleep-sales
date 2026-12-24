import json
from base64 import urlsafe_b64decode
from datetime import datetime, timedelta
from email import message_from_bytes, policy
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo, available_timezones

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.agents.models import Token
from apps.outreach.models import QueueItem
from apps.sending import plan
from apps.sending.models import Mailbox, Send
from apps.sending.tasks import send_due
from apps.workspaces.models import Workspace

TOKEN, WHO = "https://oauth2.googleapis.com/token", "https://openidconnect.googleapis.com/v1/userinfo"
SEND = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
# A Wednesday, 13:00 in Berlin.
NOON = datetime(2027, 1, 13, 12, tzinfo=ZoneInfo("UTC"))


class Clock:
    def __init__(self, monkeypatch):
        self.now = NOON
        monkeypatch.setattr(timezone, "now", lambda: self.now)

    def move(self, **by):
        self.now += timedelta(**by)


@pytest.fixture
def clock(monkeypatch):
    return Clock(monkeypatch)


@pytest.fixture
def google(fake_web, settings):
    """Everything sent, as the emails themselves."""
    settings.GOOGLE_CLIENT_ID, settings.GOOGLE_CLIENT_SECRET = "id", "secret"
    sent = []

    def answer(request):
        body = json.loads(request.content)
        email = message_from_bytes(urlsafe_b64decode(body["raw"]), policy=policy.default)
        sent.append((email, body.get("threadId")))
        return json.dumps({"id": "m", "threadId": f"t{len(sent)}"})

    scope = "openid email https://www.googleapis.com/auth/gmail.send"
    fake_web.add(TOKEN, json={"access_token": "a", "refresh_token": "their-token", "scope": scope})
    fake_web.add(WHO, json={"email": "Me@Shop.com", "email_verified": True})
    fake_web.add("https://oauth2.googleapis.com/revoke", json={})
    fake_web.add("https://dns.google/resolve", json={})
    fake_web.add(SEND, answer)
    return sent


@pytest.fixture(autouse=True)
def paid(user):
    user.paid = True
    user.save()


@pytest.fixture
def free(user):
    """Back on the free plan. Call it when that happens."""
    return lambda: User.objects.filter(pk=user.pk).update(paid=False)


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}/sending"


@pytest.fixture
def mailbox(workspace, google, clock):
    return Mailbox.objects.create(
        workspace=workspace, email="me@shop.com", refresh_token="their-token", timezone="Europe/Berlin", daily_limit=10
    )


@pytest.fixture
def person(workspace):
    def make(n=1, **changes):
        from apps.outreach.models import Person

        email = changes.pop("email", f"anna@firm{n}.com")
        status = changes.pop("email_status", "given")
        source = changes.pop("source_url", "")
        who = Person.objects.create(
            workspace=workspace, company=f"Firm {n}", domain=email.split("@")[1], email=email, email_status=status,
            source_url=source,
        )  # fmt: skip
        fields = {"status": "waiting", "subject": f"Hello {n}", "body": f"Hi Anna {n}"} | changes
        return QueueItem.objects.create(workspace=workspace, person=who, **fields)

    return make


@pytest.fixture
def approve(api, path):
    def run(*items, **more):
        emails = [{"item": i.pk, "subject": i.subject, "body": i.body, **more} for i in items]
        return api("POST", path, {"emails": emails})

    return run


def go(clock, send):
    """To the moment it's due."""
    send.refresh_from_db()
    clock.now = send.send_at + timedelta(seconds=30)
    send_due()
    send.refresh_from_db()


# Connecting


def begin(api, path, zone="Europe/Berlin"):
    url = api("POST", f"{path}/connect?zone={zone}")[1]["url"]
    return parse_qs(urlsplit(url).query)


def finish(api, **query):
    return api.client.get("/api/google/callback", query)["Location"]


def test_connecting_a_google_account(api, path, google, user, workspace, fake_web):
    # Without confirming their email first.
    asked = begin(api, path)
    assert asked["scope"] == ["openid email https://www.googleapis.com/auth/gmail.send"]
    assert asked["redirect_uri"] == ["https://sales.test/api/google/callback"]
    assert finish(api, state=asked["state"][0], code="c") == (
        f"https://sales.test/w/{workspace.key}/outreach?tab=autopilot&google=connected"
    )
    page = api("GET", path)[1]
    assert (page["mailbox"]["email"], page["mailbox"]["mode"], page["mailbox"]["timezone"]) == (
        "me@shop.com", "ask", "Europe/Berlin",
    )  # fmt: skip
    assert page["mailbox"]["records_missing"] == ["SPF", "DKIM", "DMARC"]
    assert "their-token" not in json.dumps(page)
    # The same answer can't be used twice.
    Mailbox.objects.all().delete()
    assert finish(api, state=asked["state"][0], code="c") == "https://sales.test/app"
    assert not Mailbox.objects.exists()


def test_only_the_browser_that_asked_can_finish(api, path, google, user, stranger):
    user.email_confirmed_at = timezone.now()
    user.save()
    state = begin(api, path)["state"][0]
    assert finish(stranger, state=state, code="c") == "https://sales.test/app"
    assert finish(api, state="other", code="c") == "https://sales.test/app"
    assert not Mailbox.objects.exists()


@pytest.mark.parametrize("why", ["said no", "unticked", "no address"])
def test_without_permission_nothing_is_connected(api, path, google, user, fake_web, why):
    user.email_confirmed_at = timezone.now()
    user.save()
    query = {"state": begin(api, path)["state"][0], "code": "c"}
    if why == "said no":
        query |= {"error": "access_denied", "code": ""}
    elif why == "unticked":
        fake_web.add(TOKEN, json={"access_token": "a", "refresh_token": "r", "scope": "openid email"})
    else:
        fake_web.add(WHO, json={"email": "me@shop.com", "email_verified": False})
    assert finish(api, **query).endswith("google=refused")
    assert not Mailbox.objects.exists()


def test_free_accounts_are_welcome_and_start_lower(api, path, google, user, fake_web):
    user.email_confirmed_at = timezone.now()
    user.save()
    fake_web.add(WHO, json={"email": "student@gmail.com", "email_verified": True})
    finish(api, state=begin(api, path)["state"][0], code="c")
    box = api("GET", path)[1]["mailbox"]
    assert (box["personal"], box["daily_limit"], box["most"], box["records_missing"]) == (True, 5, 20, [])


def test_disconnecting_stops_everything(api, path, mailbox, person, approve, fake_web, clock):
    approve(person())
    assert api("DELETE", f"{path}/mailbox")[1]["mailbox"] is None
    assert fake_web.called("oauth2.googleapis.com/revoke")
    clock.move(days=2)
    send_due()
    assert Send.objects.get().status == "cancelled" and not fake_web.called("messages/send")


# Sending


def test_an_approved_email_goes_out_from_their_account(api, path, mailbox, person, approve, google, clock, workspace):
    item = person()
    workspace.postal_address = "1 Road"
    workspace.save()
    assert approve(item)[1]["planned"] == 1
    send = Send.objects.get()
    assert send.send_at > clock.now
    send_due()
    assert google == []
    today = f"/workspaces/{workspace.key}/today"
    assert api("GET", today)[1]["items"] == []
    page = api("GET", f"/workspaces/{workspace.key}/outreach")[1]
    assert (page["items"], page["counts"]["waiting"]) == ([], 0)
    go(clock, send)
    [(email, _)] = google
    assert (email["From"], email["To"], email["Subject"]) == ("Sam <me@shop.com>", "anna@firm1.com", "Hello 1")
    text = email.get_content()
    assert "Hi Anna 1" in text and "1 Road" in text and "I won't write again" in text
    item.refresh_from_db()
    assert send.status == "sent" and item.status == "sent" and item.follow_up_at
    assert item.outcomes.get().action == "sent"
    # Never twice.
    clock.move(hours=1)
    send_due()
    assert len(google) == 1


def test_a_follow_up_joins_the_conversation_and_needs_a_look_first(mailbox, person, approve, google, clock):
    item = person(follow_up="One more thing")
    approve(item)
    go(clock, Send.objects.get())
    clock.now = NOON + timedelta(days=5)
    follow_up = {"subject": "", "body": "One more thing"}
    status, body = approve(item, **follow_up)
    assert status == 400 and "nobody answered" in body["detail"]
    approve(item, **follow_up, nobody_answered=True)
    go(clock, Send.objects.latest("id"))
    first, (email, thread) = google[0][0], google[1]
    assert thread == "t1" and email["Subject"] == "Re: Hello 1"
    assert email["In-Reply-To"] == first["Message-ID"]
    assert "> Hi Anna 1" in email.get_content()
    item.refresh_from_db()
    assert item.follow_ups_sent == 1


def test_a_follow_up_stays_when_they_answered(api, workspace, mailbox, person, approve, google, clock):
    item = person(follow_up="One more thing")
    approve(item)
    go(clock, Send.objects.get())
    clock.now = NOON + timedelta(days=5)
    approve(item, subject="", body="One more thing", nobody_answered=True)
    api("POST", f"/workspaces/{workspace.key}/outreach/{item.pk}/outcome", {"action": "replied"})
    send = Send.objects.latest("id")
    go(clock, send)
    assert (send.status, len(google)) == ("cancelled", 1) and "answered" in send.note


def test_what_changed_since_approval_is_checked_again(api, workspace, mailbox, person, approve, google, clock):
    blocked, done = person(1), person(2)
    approve(blocked, done)
    api("POST", f"/workspaces/{workspace.key}/do-not-contact", {"value": "firm1.com"})
    api("POST", f"/workspaces/{workspace.key}/outreach/{done.pk}/outcome", {"action": "sent"})
    clock.move(days=1)
    send_due()
    assert google == [] and {s.status for s in Send.objects.all()} == {"cancelled"}


def test_nobody_approves_what_they_have_not_read(mailbox, person, approve, api, workspace):
    item = person()
    status, body = approve(item, body="What it said before")
    assert status == 409 and not Send.objects.exists()
    approve(item)
    # And what was approved can't be changed.
    draft = {"subject": "New", "body": "New"}
    status, body = api("PUT", f"/workspaces/{workspace.key}/outreach/{item.pk}/draft", draft)
    assert status == 400 and "off the schedule" in body["detail"]
    assert api("DELETE", f"/workspaces/{workspace.key}/sending/{Send.objects.get().pk}")[0] == 200
    assert api("PUT", f"/workspaces/{workspace.key}/outreach/{item.pk}/draft", draft)[0] == 200


def test_unconfirmed_addresses_are_looked_up_first(mailbox, person, approve, fake_web, settings):
    url = "https://firm1.com/about"
    fake_web.add(url, "<p>anna@firm1.com</p>")
    assert approve(person(1, email_status="guess", source_url=url))[0] == 200
    unknown = person(2, email_status="guess")
    status, body = approve(unknown)
    assert status == 400 and "can't check" in body["detail"]
    settings.REOON_API_KEY = "our-key"
    fake_web.reoon("invalid", "safe")
    assert "may not exist" in approve(unknown)[1]["detail"]
    assert approve(unknown)[0] == 200
    unknown.person.refresh_from_db()
    assert unknown.person.email_status == "checked"


def test_the_free_plan_cannot_send(agent_for_long, api, path, workspace, mailbox, person, approve, free, google, clock):
    first, second = person(1), person(2)
    approve(first)
    free()
    page = api("GET", path)[1]
    assert "paid plan" in page["blocked"]
    for status, body in (
        api("POST", f"{path}/connect"), approve(second),
        api("POST", f"{path}/mode", {"mode": "auto", "understood": True}),
    ):  # fmt: skip
        assert status == 400 and "paid plan" in body["detail"]
    emails = [{"id": second.pk}]
    assert "paid plan" in agent_for_long.call("schedule_emails", workspace=workspace.key, emails=emails)
    # What was planned while they paid stays here too.
    send = Send.objects.get()
    go(clock, send)
    assert send.status == "cancelled" and "paid plan" in send.note and google == []
    # Leaving always works.
    assert api("DELETE", f"{path}/mailbox")[0] == 200


def test_a_hidden_address_is_never_used(mailbox, workspace, shared, approve, free):
    free()
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"), subject="A", body="B")
    status, body = approve(item)
    assert status == 400 and "paid plan" in body["detail"] and "anna@" not in json.dumps(body)


def test_one_bad_email_does_not_stop_the_batch(mailbox, person, approve):
    status, body = approve(person(1), person(2, body=""), person(3))
    assert status == 200 and body["planned"] == 2
    assert body["problems"] == ["Firm 2: Write it first."]


# What Google may answer


def test_when_permission_is_gone_sending_stops(api, path, mailbox, person, approve, google, clock, fake_web):
    approve(person())
    fake_web.add(TOKEN, status=400, json={"error": "invalid_grant"})
    send = Send.objects.get()
    go(clock, send)
    box = api("GET", path)[1]["mailbox"]
    assert send.status == "planned" and box["paused"] and "Connect it again" in box["problem"]


@pytest.mark.parametrize(
    ("status", "body", "ends"),
    [
        (429, "rateLimitExceeded", "planned"),
        (403, "Daily user sending limit exceeded", "planned"),
        (400, "Invalid To header", "failed"),
        # It may have gone out, so never again.
        (503, "", "failed"),
    ],
)
def test_what_google_refuses(mailbox, person, approve, google, clock, fake_web, status, body, ends):
    approve(person())
    fake_web.add(SEND, body, status=status)
    send = Send.objects.get()
    go(clock, send)
    assert send.status == ends
    if ends == "planned":
        assert send.send_at - clock.now > timedelta(hours=12)
    calls = len(fake_web.called("messages/send"))
    send_due()
    assert calls == len(fake_web.called("messages/send")) == 1


def test_a_lost_email_is_not_sent_again(mailbox, person, approve, google, clock):
    approve(person())
    Send.objects.update(status="sending", started_at=clock.now)
    clock.move(minutes=20)
    send_due()
    send = Send.objects.get()
    assert send.status == "failed" and "Sent folder" in send.note and google == []


def test_bounces_stop_the_account(api, path, mailbox, person, approve, google, clock):
    items = [person(1), person(2)]
    approve(*items)
    for send in Send.objects.order_by("send_at"):
        go(clock, send)
    for item in items:
        assert api("POST", f"{path}/bounced", {"item": item.pk})[0] == 200
    box = api("GET", path)[1]["mailbox"]
    assert box["paused"] and "came back" in box["problem"]
    assert api("PATCH", f"{path}/mailbox", {"paused": False})[1]["mailbox"]["problem"] == ""


# When


def test_times_are_uneven_and_inside_their_hours(mailbox, person, approve):
    approve(*[person(n) for n in range(30)])
    zone, days = ZoneInfo("Europe/Berlin"), {}
    times = sorted(s.send_at.astimezone(zone) for s in Send.objects.all())
    for moment in times:
        assert 9 <= moment.hour < 17 and moment.weekday() < 5
        days.setdefault(moment.date(), []).append(moment)
    gaps = [b - a for day in days.values() for a, b in zip(day, day[1:], strict=False)]
    assert min(gaps) >= plan.MIN_GAP
    assert len({round(gap.total_seconds()) for gap in gaps}) > len(gaps) * 0.8
    # A new account starts with 5 a day at most, however many are waiting.
    assert max(len(day) for day in days.values()) <= 5


def test_the_day_grows_slowly_with_use(mailbox, person, clock):
    day = clock.now.date()
    assert plan.allowance(mailbox, day) in range(3, 6)
    assert plan.allowance(mailbox, day) == plan.allowance(mailbox, day)
    for n in range(4):
        when = clock.now - timedelta(days=n + 1)
        Send.objects.create(item=person(n), kind="first", status="sent", sender="me@shop.com", sent_at=when)
    # 5 and 4 days of use, but never past their own limit.
    assert plan.allowance(mailbox, day) in range(7, 11)
    mailbox.daily_limit = 2
    assert plan.allowance(mailbox, day) <= 2


def test_the_limit_is_for_the_account_in_all_products(user, mailbox, person, approve, clock):
    other = Workspace.objects.create(owner=user, name="Other", reading="done")
    Mailbox.objects.create(workspace=other, email="me@shop.com", refresh_token="t", timezone="Europe/Berlin")
    approve(*[person(n) for n in range(8)])
    box = Mailbox.objects.get(workspace=other)
    today = clock.now.date()
    assert len(plan.taken(box, today)) == len(plan.taken(mailbox, today)) <= 5


def test_two_people_at_one_company_get_different_days(mailbox, person, approve):
    first, second = person(1, email="a@firm.com"), person(2, email="b@firm.com")
    approve(first, second)
    a, b = Send.objects.order_by("send_at")
    assert a.send_at.date() != b.send_at.date()
    # Neighbours at Gmail have nothing to do with each other.
    assert plan.host_of("a@gmail.com") == ""


def test_after_a_break_they_are_spread_again(mailbox, person, approve, google, clock):
    approve(*[person(n) for n in range(4)])
    clock.move(days=5, hours=1)
    for _ in range(5):
        send_due()
        clock.move(minutes=1)
    assert len(google) == 1
    assert all(s.send_at > clock.now for s in Send.objects.filter(status="planned"))


def test_new_hours_move_what_is_planned(api, path, mailbox, person, approve):
    approve(*[person(n) for n in range(3)])
    assert api("PATCH", f"{path}/mailbox", {"from_hour": 14, "to_hour": 16, "timezone": "Asia/Kolkata"})[0] == 200
    zone = ZoneInfo("Asia/Kolkata")
    assert {s.send_at.astimezone(zone).hour for s in Send.objects.all()} <= {14, 15}
    for wrong in ({"from_hour": 15}, {"timezone": "Mars/Base"}, {"daily_limit": 500}):
        assert api("PATCH", f"{path}/mailbox", wrong)[0] in (400, 422)


def test_old_time_zone_names_work():
    """Browsers in India still say Calcutta."""
    assert "Asia/Calcutta" in available_timezones()


def test_paused_means_nothing_goes_out(api, path, mailbox, person, approve, google, clock):
    approve(person())
    api("PATCH", f"{path}/mailbox", {"paused": True})
    go(clock, Send.objects.get())
    assert google == []


# Agents


@pytest.fixture
def agent_for_long(connected):
    """These tests are weeks later, when a token would have been renewed."""
    Token.objects.update(expires_at=NOON + timedelta(days=60))
    return connected


def test_an_agent_that_looked_need_not_be_asked_twice(
    agent_for_long, workspace, mailbox, person, approve, google, clock
):
    item = person(follow_up="One more thing")
    approve(item)
    go(clock, Send.objects.get())
    clock.now = NOON + timedelta(days=5)
    words = {"subject": "", "body": "One more thing"}
    for looked, saved in ((False, 0), (True, 1)):
        emails = [{"id": item.pk, "no_answer_seen": looked}]
        assert agent_for_long.call("schedule_emails", workspace=workspace.key, emails=emails)["saved"] == saved
    # That was too long ago.
    clock.move(days=4)
    assert approve(item, **words)[0] == 400
    clock.move(days=-4)
    assert approve(item, **words)[0] == 200


def test_an_agent_asks_and_a_person_approves(
    agent_for_long, workspace, mailbox, person, approve, api, path, google, clock
):
    item = person(written_subject="Hello 1", written_body="Hi Anna 1")
    call = {"workspace": workspace.key, "emails": [{"id": item.pk, "not_before": "2027-01-18T10:00:00"}]}
    assert agent_for_long.call("schedule_emails", **call)["results"][0]["status"] == "needs_approval"
    assert api("GET", f"/workspaces/{workspace.key}/today")[1]["to_approve"] == 1
    clock.move(days=9)
    send_due()
    assert google == []
    clock.now = NOON
    # It may still improve what nobody approved. They then see the new words.
    agent_for_long.call(
        "save_drafts", workspace=workspace.key, drafts=[{"id": item.pk, "subject": "S", "body": "Better"}]
    )
    assert api("GET", path)[1]["proposed"][0]["body"] == "Better"
    assert approve(item)[0] == 409
    item.refresh_from_db()
    assert approve(item)[0] == 200
    assert Send.objects.get().send_at.astimezone(ZoneInfo("Europe/Berlin")).date().isoformat() >= "2027-01-18"
    drafts = [{"id": item.pk, "subject": "S", "body": "Something else"}]
    assert agent_for_long.call("save_drafts", workspace=workspace.key, drafts=drafts)["saved"] == 0


def test_on_autopilot_it_goes_out_by_itself_after_an_hour(
    agent_for_long, workspace, mailbox, person, api, path, google, clock
):
    status, body = api("POST", f"{path}/mode", {"mode": "auto"})
    assert status == 400 and "warning" in body["detail"]
    assert api("POST", f"{path}/mode", {"mode": "auto", "understood": True})[1]["mailbox"]["mode"] == "auto"
    item = person()
    result = agent_for_long.call("schedule_emails", workspace=workspace.key, emails=[{"id": item.pk}])["results"][0]
    send = Send.objects.get()
    assert result["status"] == "scheduled" and send.send_at >= clock.now + timedelta(hours=1)
    # Switching it off brings back what nobody approved.
    api("POST", f"{path}/mode", {"mode": "ask"})
    send.refresh_from_db()
    assert send.status == "proposed"
    api("POST", f"{path}/mode", {"mode": "auto", "understood": True})
    agent_for_long.call("unschedule_emails", workspace=workspace.key, ids=[item.pk])
    agent_for_long.call("schedule_emails", workspace=workspace.key, emails=[{"id": item.pk}])
    go(clock, Send.objects.latest("id"))
    assert len(google) == 1
    emails = agent_for_long.call("list_schedule", workspace=workspace.key)
    assert emails["emails"][0]["status"] == "sent" and "their-token" not in json.dumps(emails)
    agent_for_long.call("report_bounces", workspace=workspace.key, ids=[item.pk])
    assert workspace.do_not_contact.get().value == "anna@firm1.com"


def test_an_agent_cannot_switch_autopilot_on(agent_for_long, workspace, mailbox):
    from apps.agents.tools import TOOLS

    assert not [name for name, tool in TOOLS.items() if "mode" in tool.schema.model_fields or "autopilot" in name]
    refused = agent_for_long.call("schedule_emails", workspace=workspace.key, emails=[{"id": 1}], mode="auto")
    mailbox.refresh_from_db()
    assert mailbox.mode == "ask" and refused


def test_others_cannot_see_or_change_it(stranger, path, mailbox, person):
    item = person()
    emails = {"emails": [{"item": item.pk, "subject": item.subject, "body": item.body}]}
    for method, where, body in (
        ("GET", "", None), ("POST", "", emails), ("PATCH", "/mailbox", {"paused": True}), ("DELETE", "/mailbox", None),
        ("POST", "/mode", {"mode": "auto", "understood": True}), ("POST", "/connect", {}),
        ("POST", "/bounced", {"item": item.pk}),
    ):  # fmt: skip
        assert stranger(method, path + where, body)[0] == 404
    assert User.objects.count() == 2 and not Send.objects.exists()
