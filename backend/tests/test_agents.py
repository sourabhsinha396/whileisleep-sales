import json
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from django.utils import timezone

from apps.accounts.models import ApiKey
from apps.agents.models import Connection, Token
from apps.agents.oauth import allowed_redirect, same_redirect
from apps.outreach.models import DoNotContact, Outcome, Person, QueueItem
from apps.workspaces.models import Audience, Fact, Workspace

from .conftest import CALLBACK, MODERN, VERIFIER, code_from


@pytest.fixture
def draft():
    return {"subject": "Your launch", "body": "Hi Anna,\n\nSaw the launch. How do you screen?\n\nSam"}


# Signing in


def test_an_agent_finds_out_where_to_sign_in(agent):
    response = agent.rpc("tools/list")
    assert response.status_code == 401
    where = urlsplit(response["WWW-Authenticate"].split('resource_metadata="')[1].split('"')[0])
    about = agent.http.get(where.path).json()
    assert about["resource"] == "https://sales.test/mcp"
    server = agent.http.get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == about["authorization_servers"][0]
    assert server["code_challenge_methods_supported"] == ["S256"]


def test_a_person_lets_an_agent_in(agent, api, workspace):
    asked = agent.ask()
    assert api("POST", "/connect/check", asked)[1] == {"name": "Claude", "goes_to": "claude.ai"}
    url = api("POST", "/connect/allow", {**asked, "workspaces": [workspace.key]})[1]["url"]
    query = parse_qs(urlsplit(url).query)
    assert url.startswith(CALLBACK) and query["state"] == ["s1"] and query["iss"] == ["https://sales.test"]
    trade = {"grant_type": "authorization_code", "code": query["code"][0], "client_id": asked["client_id"]}
    status, tokens = agent.trade(**trade, code_verifier=VERIFIER)
    assert status == 200 and tokens["token_type"] == "Bearer"
    # A code works once.
    assert agent.trade(**trade, code_verifier=VERIFIER) == (
        400, {"error": "invalid_grant", "error_description": "This code was used or has expired."}
    )  # fmt: skip


@pytest.mark.parametrize(
    "wrong", [{"code_verifier": "x" * 50}, {"client_id": "other"}, {"redirect_uri": "https://a.b/"}]
)
def test_a_stolen_code_is_useless(agent, api, workspace, wrong):
    asked = agent.ask()
    url = api("POST", "/connect/allow", {**asked, "workspaces": [workspace.key]})[1]["url"]
    data = {"code_verifier": VERIFIER, "client_id": asked["client_id"], **wrong}
    assert agent.trade(grant_type="authorization_code", code=code_from(url), **data)[0] == 400
    assert not Connection.objects.exists()


@pytest.mark.parametrize(
    "change",
    [
        {"redirect_uri": "https://evil.test/"},
        {"code_challenge_method": "plain"},
        {"code_challenge": ""},
        {"client_id": "nobody"},
        {"resource": "https://other.test/mcp"},
        {"response_type": "token"},
    ],
)
def test_a_bad_request_never_gets_an_answer(agent, api, workspace, change):
    asked = agent.ask(**change)
    assert api("POST", "/connect/check", asked)[0] == 400
    assert api("POST", "/connect/allow", {**asked, "workspaces": [workspace.key]})[0] == 400
    assert api("POST", "/connect/deny", asked)[0] == 400


def test_only_your_own_products_can_be_shared(agent, stranger, anyone, workspace):
    asked = {**agent.ask(), "workspaces": [workspace.key]}
    assert stranger("POST", "/connect/allow", asked)[0] == 400
    assert anyone("POST", "/connect/allow", asked)[0] == 401


def test_the_claude_desktop_app_signs_in(agent, api, workspace, caplog):
    back = "claude://claude.ai/mcp-auth-callback/sdk"
    status, client = agent.register(back)
    asked = agent.ask(client_id=client["client_id"], redirect_uri=back)
    assert status == 201 and api("POST", "/connect/check", asked)[1]["goes_to"] == "the claude app"
    url = api("POST", "/connect/allow", {**asked, "workspaces": [workspace.key]})[1]["url"]
    assert url.startswith(f"{back}?code=")
    # One we don't know is written down, so that we can allow it.
    assert agent.register("other://x/callback")[0] == 400 and "other://x/callback" in caplog.text


def test_where_answers_may_go():
    assert allowed_redirect("cursor://anysphere.cursor-mcp/oauth/callback")
    assert allowed_redirect("http://127.0.0.1:3118/callback")
    for uri in ("javascript:alert(1)", "http://evil.test/", "data:text/html,x", "https://a.b/#x", "https:///x", None):
        assert not allowed_redirect(uri)
    assert same_redirect("http://localhost:5000/cb", "http://localhost:9/cb")
    assert not same_redirect("http://localhost:5000/other", "http://localhost:9/cb")
    assert not same_redirect("https://a.b:1/cb", "https://a.b/cb")


def test_a_client_can_be_known_by_its_own_address(agent, api, fake_web):
    address = "https://chatgpt.com/oauth/client.json"
    about = {"client_id": address, "client_name": "ChatGPT", "redirect_uris": ["https://chatgpt.com/cb"]}
    fake_web.add(address, json=about)
    asked = agent.ask(client_id=address, redirect_uri="https://chatgpt.com/cb")
    assert api("POST", "/connect/check", asked)[1]["name"] == "ChatGPT"
    fake_web.add("https://evil.test/client.json", json=about)
    asked["client_id"] = "https://evil.test/client.json"
    assert api("POST", "/connect/check", asked)[0] == 400


def test_refreshing_and_a_copied_token(connected):
    data = {"grant_type": "refresh_token", "client_id": connected.client_id}
    status, fresh = connected.trade(refresh_token=connected.refresh, **data)
    assert status == 200 and fresh["refresh_token"] != connected.refresh
    # The answer got lost, so it asks again.
    assert connected.trade(refresh_token=connected.refresh, **data)[0] == 200
    Token.objects.filter(used_at__isnull=False).update(used_at=timezone.now() - timedelta(minutes=5))
    assert connected.trade(refresh_token=connected.refresh, **data)[0] == 400
    assert not Connection.objects.exists()
    connected.token = fresh["access_token"]
    assert connected.rpc("ping").status_code == 401


def test_disconnecting_and_expiry(connected, api, stranger):
    row = api("GET", "/connections")[1][0]
    assert (row["name"], row["workspaces"]) == ("Claude", ["Tests4Hire"])
    assert stranger("DELETE", f"/connections/{row['id']}")[0] == 404
    Token.objects.update(expires_at=timezone.now())
    assert connected.rpc("ping").status_code == 401
    Token.objects.update(expires_at=timezone.now() + timedelta(hours=1))
    assert connected.rpc("ping").status_code == 200
    api("DELETE", f"/connections/{row['id']}")
    assert connected.rpc("ping").status_code == 401


# The protocol


def test_older_clients_shake_hands(connected):
    result = connected.rpc("initialize", {"protocolVersion": "2025-06-18"}).json()["result"]
    assert result["protocolVersion"] == "2025-06-18" and "Never say that an email was sent" in result["instructions"]
    # People don't do this by hand.
    assert "from the person's mailbox" in result["instructions"]
    assert connected.rpc("initialize", {"protocolVersion": "1999"}).json()["result"]["protocolVersion"] == "2025-11-25"
    done = connected.http.post(
        "/mcp", '{"jsonrpc":"2.0","method":"notifications/initialized"}', content_type="application/json",
        headers={"Authorization": f"Bearer {connected.token}"},
    )  # fmt: skip
    assert done.status_code == 202
    assert connected.http.get("/mcp", headers={"Authorization": f"Bearer {connected.token}"}).status_code == 405


def test_current_clients_say_who_they_are_each_time(connected):
    meta = {"io.modelcontextprotocol/protocolVersion": MODERN, "io.modelcontextprotocol/clientCapabilities": {}}
    headers = {"MCP-Protocol-Version": MODERN, "Mcp-Method": "server/discover"}
    found = connected.rpc("server/discover", {"_meta": meta}, headers).json()["result"]
    assert MODERN in found["supportedVersions"] and found["resultType"] == "complete"
    call = {"name": "list_products", "arguments": {}, "_meta": meta}
    headers |= {"Mcp-Method": "tools/call", "Mcp-Name": "list_products"}
    assert connected.rpc("tools/call", call, headers).json()["result"]["isError"] is False
    wrong = connected.rpc("tools/call", call, {**headers, "Mcp-Name": "other"})
    assert (wrong.status_code, wrong.json()["error"]["code"]) == (400, -32020)
    old = connected.rpc("tools/list", headers={"MCP-Protocol-Version": "2020-01-01"})
    assert (old.status_code, old.json()["error"]["code"]) == (400, -32022)


def test_what_is_refused(connected):
    assert connected.rpc("tools/list", headers={"Origin": "https://evil.test"}).status_code == 403
    assert connected.rpc("nothing/here").status_code == 404
    assert connected.rpc("tools/call", {"name": "nope"}).json()["error"]["code"] == -32602
    bad = connected.http.post(
        "/mcp", "[1", content_type="application/json", headers={"Authorization": f"Bearer {connected.token}"}
    )
    assert bad.json()["error"]["code"] == -32700


def test_tools_are_described(connected):
    tools = connected.rpc("tools/list").json()["result"]["tools"]
    assert [t["name"] for t in tools] == [
        "list_products", "get_credits", "get_product", "list_people", "find_people", "find_people_at",
        "check_before_writing", "find_emails",
        "save_people", "save_drafts", "update_people", "save_follow_ups", "save_linkedin_notes",
        "record_outcome", "save_answers", "block_contacts",
        "list_schedule", "schedule_emails", "unschedule_emails", "report_bounces",
        "list_outliers", "search_youtube", "watch_channels", "save_video_ideas",
        "list_reddit_posts", "find_reddit_posts", "save_reddit_replies",
        "list_x_posts", "search_x", "follow_x_accounts", "save_x_drafts", "suggest_change",
    ]  # fmt: skip
    assert [t["name"] for t in tools if t["annotations"]["readOnlyHint"]] == [
        "list_products", "get_credits", "get_product", "list_people", "check_before_writing", "list_schedule",
        "list_outliers", "list_reddit_posts", "list_x_posts",
    ]  # fmt: skip
    assert all(t["inputSchema"]["type"] == "object" and len(t["description"]) > 40 for t in tools)


# The tools


def test_an_agent_adds_people_with_drafts(connected, workspace, draft, fake_web):
    hiring = Audience.objects.create(workspace=workspace, name="Hiring managers")
    person = {"company": "Hirely", "name": "Anna Ek", "about": "Launched in 2026", "reason": "Hiring now"}
    result = connected.call(
        "save_people", workspace=workspace.key,
        people=[
            {"website": "hirely.com", "email": "anna@hirely.com", "audience": hiring.id, **person, **draft},
            {"website": "not a site", "reason": "x"},
            {"website": "other.com", "reason": "x", "audience": 999},
        ],
    )  # fmt: skip
    assert result["saved"] == 1
    assert [r["status"] for r in result["results"]] == ["waiting", "not_saved", "not_saved"]
    item = QueueItem.objects.get()
    assert (item.body, item.written_body, item.audience) == (draft["body"], draft["body"], hiring)
    # Private to them, and not shown as checked just because an agent says so.
    assert (item.person.workspace, item.person.email_status) == (workspace, Person.EmailStatus.GUESS)
    assert connected.call("list_people", workspace=workspace.key)["people"][0]["company"] == "Hirely"


def test_without_an_address_we_look_for_one(connected, workspace, draft, fake_web, django_capture_on_commit_callbacks):
    fake_web.add("https://hirely.com/", '<title>Hirely</title><a href="mailto:anna@hirely.com">Write</a>')
    fake_web.mail()
    with django_capture_on_commit_callbacks(execute=True):
        people = [{"website": "hirely.com", "reason": "Hiring", **draft}]
        assert (
            connected.call("save_people", workspace=workspace.key, people=people)["results"][0]["status"] == "finding"
        )
    item = QueueItem.objects.get()
    assert (item.status, item.person.email, item.body) == ("waiting", "anna@hirely.com", draft["body"])


def test_who_was_blocked_stays_blocked(connected, workspace):
    DoNotContact.objects.create(workspace=workspace, value="hirely.com")
    people = [{"website": "hirely.com", "reason": "x", "email": "anna@hirely.com"}]
    assert connected.call("save_people", workspace=workspace.key, people=people)["saved"] == 0


def test_a_made_up_number_is_refused(connected, workspace, shared):
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"), is_first=True)
    drafts = [{"id": item.id, "subject": "Faster", "body": "We cut screening by 40%."}]
    result = connected.call("save_drafts", workspace=workspace.key, drafts=drafts)
    assert "40" in result["results"][0]["why"]
    Fact.objects.create(workspace=workspace, kind="proof", text="Cuts screening time by 40%")
    assert connected.call("save_drafts", workspace=workspace.key, drafts=drafts)["saved"] == 1


def test_a_draft_they_changed_is_left_alone(connected, api, workspace, shared, draft):
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"), is_first=True)
    again = {"workspace": workspace.key, "drafts": [{"id": item.id, **draft}]}
    assert connected.call("save_drafts", **again)["saved"] == 1
    assert connected.call("save_drafts", **again)["saved"] == 1
    api("PUT", f"/workspaces/{workspace.key}/outreach/{item.id}/draft", {"subject": "Mine", "body": "My words"})
    assert connected.call("save_drafts", **again)["saved"] == 0
    item.refresh_from_db()
    assert item.body == "My words"


def test_hidden_addresses_stay_hidden(connected, workspace, shared, draft):
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"))
    assert "anna@" not in str(connected.call("list_people", workspace=workspace.key))
    drafts = [{"id": item.id, **draft}]
    assert connected.call("save_drafts", workspace=workspace.key, drafts=drafts)["saved"] == 0
    assert "can't see this address" in connected.call(
        "record_outcome", workspace=workspace.key, id=item.id, action="sent"
    )


def test_it_learns_what_the_person_did(connected, api, workspace, shared, draft):
    hiring = Audience.objects.create(workspace=workspace, name="Hiring managers")
    for name in ("one", "two", "three"):
        QueueItem.objects.create(
            workspace=workspace, person=shared(f"{name}.com"), is_first=True, audience=hiring, subject="A", body="B",
            written_subject="A", written_body="B",
        )  # fmt: skip
    one, two, three = QueueItem.objects.order_by("id")
    api("PUT", f"/workspaces/{workspace.key}/outreach/{one.id}/draft", {"subject": "A", "body": "Shorter"})
    for item, action, more in ((one, "sent", {}), (one, "replied", {}), (two, "sent", {}),
                               (three, "skip", {"reason": "not_a_fit"})):  # fmt: skip
        assert connected.call("record_outcome", workspace=workspace.key, id=item.id, action=action, **more)["id"]
    learned = connected.call("get_product", workspace=workspace.key)["learned"]
    assert learned["results"] == [
        {"audience": "Hiring managers", "sent": 2, "replied": 1, "replied_after_a_follow_up": 0}
    ]
    assert learned["they_changed"] == [{"you_wrote": "B", "they_sent": "Shorter"}]
    assert learned["they_skipped"] == [{"company": "Three", "why": "not_a_fit"}]
    assert learned["got_a_reply"][0]["body"] == "Shorter"
    assert Outcome.objects.count() == 4


def test_suggestions_wait_for_a_yes(connected, api, stranger, workspace):
    path = f"/workspaces/{workspace.key}/suggestions"
    fact = {"kind": "proof", "text": "Used by 12 teams"}
    connected.call("suggest_change", workspace=workspace.key, fact=fact, why="On your homepage")
    again = connected.call("suggest_change", workspace=workspace.key, fact=fact)
    assert again["status"] == "already_suggested"
    connected.call("suggest_change", workspace=workspace.key, audience={"name": "Recruiters"})
    assert "either" in connected.call("suggest_change", workspace=workspace.key)
    assert not workspace.facts.exists()
    first, second = api("GET", path)[1]
    assert first["why"] == "On your homepage"
    assert stranger("POST", f"{path}/{first['id']}/accept")[0] == 404
    api("POST", f"{path}/{first['id']}/accept")
    api("DELETE", f"{path}/{second['id']}")
    assert workspace.facts.get().origin == "agent" and not workspace.audiences.exists()
    assert api("GET", path)[1] == []


def test_an_agent_follows_the_persons_instructions(connected, api, workspace):
    path, key = f"/workspaces/{workspace.key}", workspace.key

    def read():
        return connected.call("get_product", workspace=key)["instructions"]

    assert read() == ""
    assert api("PATCH", path, {"agent_instructions": " Careers pages first "})[0] == 200
    connected.call("suggest_change", workspace=key, instruction={"text": "Then careers@"}, why="You said so")
    # Not before they accept it.
    assert read() == "Careers pages first"
    (one,) = api("GET", f"{path}/suggestions")[1]
    assert api("POST", f"{path}/suggestions/{one['id']}/accept")[0] == 200
    assert read() == "Careers pages first\nThen careers@"
    assert not workspace.facts.exists()

    assert api("PATCH", path, {"agent_instructions": "x" * 2001})[0] == 422
    api("PATCH", path, {"agent_instructions": "x" * 1999})
    connected.call("suggest_change", workspace=key, instruction={"text": "One more"})
    (one,) = api("GET", f"{path}/suggestions")[1]
    status, body = api("POST", f"{path}/suggestions/{one['id']}/accept")
    assert status == 400 and "full" in body["detail"]
    assert len(read()) == 1999 and workspace.suggestions.exists()


@pytest.fixture
def fix(connected, workspace):
    """Corrects the one person in the queue. Returns the answer for them."""

    def fix(**changes):
        row = {"id": workspace.items.get().id, **changes}
        answer = connected.call("update_people", workspace=workspace.key, people=[row])
        assert isinstance(answer, dict), answer
        return answer["results"][0]

    return fix


@pytest.fixture
def marta(workspace, draft):
    person = Person.objects.create(
        workspace=workspace, name="Marta Lindqvist", role="CTO", company="Order", domain="orderly.com",
        email="support@orderly.com", email_status="published", linkedin="https://www.linkedin.com/in/marta",
    )  # fmt: skip
    texts = {**draft, "written_subject": draft["subject"], "written_body": draft["body"], "linkedin_note": "Hi Marta"}
    return QueueItem.objects.create(workspace=workspace, person=person, **texts)


SEEN = {"email": "Marta@orderly.com", "source_url": "https://orderly.com/jobs"}


def test_an_agent_replaces_a_shared_address(fix, marta, workspace):
    assert "source_url" in fix(email="marta@orderly.com")["why"]
    assert "what to change" in fix()["why"]
    assert fix(**SEEN)["status"] == "waiting"
    marta.refresh_from_db()
    person = marta.person
    assert (person.email, person.email_status, person.source_url) == ("marta@orderly.com", "guess", SEEN["source_url"])
    # Still the same person, so the rest stays.
    assert person.linkedin and marta.body and marta.linkedin_note == "Hi Marta"
    DoNotContact.objects.create(workspace=workspace, value="ceo@orderly.com")
    assert "not to be contacted" in fix(**SEEN | {"email": "ceo@orderly.com"})["why"]


def test_someone_else_needs_a_new_draft(fix, marta, draft):
    Person.objects.update(email="marta@orderly.com")
    assert "somebody else" in fix(name="Alan Ek")["why"]
    saved = fix(name="Alan Ek", **draft | {"body": "Hi Alan, how do you screen?"})
    # Marta's address and page aren't Alan's.
    assert (saved["status"], saved["email"]) == ("no_email", "")
    marta.refresh_from_db()
    assert (marta.person.name, marta.person.linkedin, marta.person.role) == ("Alan Ek", "", "")
    assert marta.linkedin_note == "" and marta.body.startswith("Hi Alan")


def test_what_an_agent_may_not_correct(fix, marta, workspace):
    def refused(**changes):
        answer = fix(**changes)
        assert answer["status"] == "not_saved"
        return answer["why"]

    Person.objects.update(email_status="given")
    assert "gave this address" in refused(**SEEN)
    Person.objects.update(email_status="checked", email="k@orderly.com")
    assert "checked" in refused(**SEEN)
    Person.objects.update(email_status="published")
    Person.objects.create(workspace=workspace, company="Order", domain="orderly.com", email="marta@orderly.com")
    assert "already have" in refused(**SEEN)
    QueueItem.objects.update(body="My own words")
    assert "changed this draft" in refused(name="Alan Ek", subject="Hi", body="Hi Alan")
    for status in ("sent", "replied", "skipped", "finding"):
        QueueItem.objects.update(status=status)
        refused(role="CEO")
    QueueItem.objects.update(status="waiting", linkedin_at=timezone.now())
    assert "written to" in refused(role="CEO")
    QueueItem.objects.update(linkedin_at=None)
    marta.person.refresh_from_db()
    assert (marta.person.role, marta.person.email) == ("CTO", "k@orderly.com")


def test_an_agent_sees_only_what_it_was_given(connected, user, workspace):
    other = Workspace.objects.create(owner=user, name="Other", reading="done")
    assert [w["key"] for w in connected.call("list_products")] == [workspace.key]
    for tool in ("get_product", "list_people"):
        assert "weren't given" in connected.call(tool, workspace=other.key)


def test_it_says_when_the_website_is_still_being_read(connected, workspace):
    assert connected.call("get_product", workspace=workspace.key)["note"] == ""
    Workspace.objects.update(reading="reading")
    assert "still reading" in connected.call("get_product", workspace=workspace.key)["note"]


def test_a_wrong_call_says_what_to_fix(connected, workspace):
    assert "people" in connected.call("save_people", workspace=workspace.key)
    assert "limit" in connected.call("list_people", workspace=workspace.key, limit=9999)


def test_it_writes_the_next_follow_up(connected, api, workspace, shared):
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"), is_first=True, body="B")

    def write(text):
        rows = [{"id": item.id, "text": text}]
        return connected.call("save_follow_ups", workspace=workspace.key, follow_ups=rows)

    assert write("Too early")["saved"] == 0
    connected.call("record_outcome", workspace=workspace.key, id=item.id, action="sent")
    assert write("It takes 90 days")["saved"] == 0
    assert write("One more thing")["saved"] == 1
    assert connected.call("list_people", workspace=workspace.key, view="follow_up")["people"] == []
    QueueItem.objects.update(follow_up_at=timezone.now())
    assert connected.call("list_people", workspace=workspace.key, view="follow_up")["people"][0]["id"] == item.id
    api(
        "PUT",
        f"/workspaces/{workspace.key}/outreach/{item.id}/draft",
        {"subject": "", "body": "", "follow_up": "My words"},
    )
    assert write("Mine again")["saved"] == 0
    connected.call("record_outcome", workspace=workspace.key, id=item.id, action="replied")
    assert write("After they answered")["saved"] == 0


def test_video_ideas_need_a_real_outlier(connected, workspace, user):
    refused = connected.call("search_youtube", workspace=workspace.key, topics=[{"topic": "hiring developers"}])
    assert refused["saved"] == 0 and "paid plan" in refused["results"][0]["why"]
    now = timezone.now()
    channel = workspace.channels.create(youtube_id="UC1", title="Hiring Talks", read_at=now)
    seen = {"published_at": now, "read_at": now, "usual_views": 1000}
    video = channel.videos.create(youtube_id="a", title="Interviews lie", views=9000, times_usual=9, **seen)
    channel.videos.create(youtube_id="b", title="Usual", views=1100, times_usual=1.1, **seen)
    listed = connected.call("list_outliers", workspace=workspace.key)
    assert [(v["id"], v["times_usual"]) for v in listed["videos"]] == [(video.id, 9)]

    def save(title, video_id):
        ideas = [{"title": title, "hook": "Show it", "videos": [video_id]}]
        return connected.call("save_video_ideas", workspace=workspace.key, ideas=ideas)["saved"]

    assert (save("What an interview misses", video.id), save("Made up", 9999)) == (1, 0)
    workspace.ideas.update(status="skipped", reason="off_topic")
    learned = connected.call("get_product", workspace=workspace.key)["learned"]["video_ideas"]
    assert learned == [{"title": "What an interview misses", "status": "skipped", "why_skipped": "off_topic"}]


def test_an_agent_writes_reddit_replies(connected, workspace, settings):
    post = workspace.reddit_posts.create(
        reddit_id="a", subreddit="hiring", title="How?", url="https://www.reddit.com/r/hiring/comments/a/",
        posted_at=timezone.now(),
    )  # fmt: skip
    listed = connected.call("list_reddit_posts", workspace=workspace.key)
    assert [p["id"] for p in listed["posts"]] == [post.id]

    def save(reply):
        replies = [{"id": post.id, "reply": reply}, {"id": 9999, "reply": "x"}]
        return connected.call("save_reddit_replies", workspace=workspace.key, replies=replies)["results"][0]["status"]

    assert listed["reply_style"]["most_words"] == 40
    assert save("word " * 41) == "not_saved"
    workspace.reply_length, workspace.reply_instructions = "medium", "Suggest free things first"
    workspace.save()
    style = connected.call("list_reddit_posts", workspace=workspace.key)["reply_style"]
    assert style["their_instructions"] == "Suggest free things first" and "four sentences" in style["length"]
    assert (save("word " * 41), save("word " * 101)) == ("saved", "not_saved")
    assert save("Ask for a small real task") == "saved"
    workspace.reddit_posts.update(reply="My own words")
    assert save("Again") == "not_saved"
    workspace.reddit_posts.update(status="replied")
    learned = connected.call("get_product", workspace=workspace.key)["learned"]
    changed = {"you_wrote": "Ask for a small real task", "they_posted": "My own words"}
    assert learned["reddit_replies_they_changed"] == [changed]


def test_an_agent_starts_a_reddit_search(connected, workspace, settings, user):
    user.email_confirmed_at = timezone.now()
    user.save()
    settings.APIFY_API_KEY = "k"
    found = connected.call(
        "find_reddit_posts", workspace=workspace.key, add_subreddits=[{"subreddit": "r/hiring", "rules": "No links"}]
    )
    assert found["status"] == "started" and found["subreddits"] == [{"status": "saved", "subreddit": "hiring"}]
    assert workspace.subreddits.get().rules == "No links"


def test_an_agent_works_with_x(connected, workspace, user, fake_web, settings, django_capture_on_commit_callbacks):
    from tests.test_x import FakeX

    settings.X_BEARER_TOKEN, settings.OPENROUTER_API_KEY = "our-token", "k"
    user.email_confirmed_at = timezone.now()
    user.save()
    FakeX(fake_web)
    fake_web.ai({"topics": ["loose tea"]}, {"posts": [1, 2, 3, 4, 5]})
    with django_capture_on_commit_callbacks(execute=True):
        assert "list_x_posts" in connected.call("search_x", workspace=workspace.key)["next"]
    listed = connected.call("list_x_posts", workspace=workspace.key)
    assert len(listed["posts"]) == 5 and "once" in listed["why_you_cannot_look_now"]
    refused = connected.call("search_x", workspace=workspace.key, topics=[{"topic": "tea"}])
    assert "paid plan" in json.dumps(refused)
    user.paid = True
    user.save()
    connected.call("follow_x_accounts", workspace=workspace.key, accounts=[{"account": "@teaman"}])
    listed = connected.call("list_x_posts", workspace=workspace.key)
    assert listed["posts"][0]["times_usual"] == 9
    post = listed["posts"][0]["id"]
    connected.call("save_x_drafts", workspace=workspace.key, drafts=[{"text": "Hi", "post": post, "is_reply": True}])
    assert connected.call("list_x_posts", workspace=workspace.key)["drafts_already_there"][0]["text"] == "Hi"
    assert "our-token" not in json.dumps(listed)


def test_an_agent_says_what_they_answered_and_drafts_the_answer(connected, api, workspace, shared):
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"), is_first=True, body="Hi")
    key, answers = workspace.key, [{"id": item.id, "answer": "Yes, it works with Greenhouse. Shall I show you?"}]
    assert "haven't answered" in connected.call("save_answers", workspace=key, answers=answers)["results"][0]["why"]
    connected.call("record_outcome", workspace=key, id=item.id, action="sent")
    said = "Asks whether it works with Greenhouse."
    connected.call("record_outcome", workspace=key, id=item.id, action="replied", kind="question", said=said)
    assert connected.call("save_answers", workspace=key, answers=answers)["saved"] == 1
    (person,) = connected.call("list_people", workspace=key, view="replied")["people"]
    assert (person["reply_kind"], person["reply_said"], person["answer"]) == ("question", said, answers[0]["answer"])
    # Once they changed it, it is theirs.
    api("PUT", f"/workspaces/{key}/outreach/{item.id}/answer", {"answer": "My own words"})
    assert connected.call("save_answers", workspace=key, answers=answers)["saved"] == 0
    assert connected.call("record_outcome", workspace=key, id=item.id, action="meeting")["status"] == "replied"


def test_an_agent_decides_who_is_never_written_to(connected, workspace, shared):
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"), is_first=True)
    values = [{"value": "https://Hirely.com/about"}, {"value": "sam@other.test"}, {"value": "not a site"}]
    result = connected.call("block_contacts", workspace=workspace.key, values=values)
    assert result["saved"] == 2 and result["results"][2]["status"] == "not_saved"
    assert set(workspace.do_not_contact.values_list("value", flat=True)) == {"hirely.com", "sam@other.test"}
    item.refresh_from_db()
    assert item.status == "skipped"


def test_a_draft_with_a_placeholder_is_refused(connected, workspace, shared):
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"), is_first=True)
    drafts = [{"id": item.id, "subject": "Your launch", "body": "Hi [First Name],\n\nSaw the launch.\n\nSam"}]
    result = connected.call("save_drafts", workspace=workspace.key, drafts=drafts)
    assert result["saved"] == 0 and "[First Name]" in result["results"][0]["why"]


def test_an_agent_can_see_what_is_left_before_spending(connected, user):
    left = connected.call("get_credits")
    assert (left["plan"], left["credits_left"], left["takes"]["email"], left["takes_nothing"]) == ("free", 6, 2, [])
    ApiKey.objects.create(user=user, service="icypeas", value="their-own", ending="-own")
    assert connected.call("get_credits")["takes_nothing"] == ["emails"]
