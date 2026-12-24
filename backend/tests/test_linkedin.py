"""Notes that people send by hand on LinkedIn."""

import pytest

from apps.outreach.models import Person, QueueItem
from apps.workspaces.models import Fact

PAGE = "https://www.linkedin.com/in/bea"
TEXTS = {"note": "Hi Bea, I build hiring tests.", "message": "Hi Bea, do you test people before you hire them?"}


@pytest.fixture
def lead(workspace):
    person = Person.objects.create(
        workspace=workspace, name="Bea Lund", role="Owner", company="Smile", domain="smile.test", linkedin=PAGE,
        from_icypeas=True,
    )  # fmt: skip
    return QueueItem.objects.create(workspace=workspace, person=person, status="lead")


@pytest.fixture
def path(workspace, lead):
    return f"/workspaces/{workspace.key}/outreach/{lead.id}"


@pytest.fixture
def act(api, path):
    return lambda action: api("POST", f"{path}/outcome", {"action": action})


@pytest.fixture
def ids(api, workspace):
    def view(name):
        answer = api("GET", f"/workspaces/{workspace.key}/outreach?view={name}")[1]
        assert answer["counts"][name] == len(answer["items"])
        return [row["id"] for row in answer["items"]]

    return view


def test_someone_without_an_address_moves_to_sent(api, path, act, ids, lead, workspace):
    assert api("PUT", f"{path}/linkedin", TEXTS)[1]["linkedin_note"] == TEXTS["note"]
    assert (ids("waiting"), ids("sent")) == ([lead.id], [])
    status, row = act("connected")
    assert (status, row["status"], row["sent_at"], bool(row["linkedin_at"])) == (200, "lead", None, True)
    assert (ids("waiting"), ids("sent")) == ([], [lead.id])
    # What was sent stays, and the message can still change.
    row = api("PUT", f"{path}/linkedin", {"note": "Other", "message": "Better"})[1]
    assert (row["linkedin_note"], row["linkedin_message"]) == (TEXTS["note"], "Better")
    assert act("connected")[0] == 400
    assert act("messaged")[0] == 200
    assert act("messaged")[0] == 400
    today = api("GET", f"/workspaces/{workspace.key}/today")[1]
    assert (today["leads"], today["sent_this_week"], today["replied_this_week"]) == (0, 1, 0)
    assert act("replied")[1]["status"] == "replied"
    assert act("undo")[1]["status"] == "lead"
    assert ids("sent") == [lead.id]


def test_taking_it_back(act, ids, lead):
    act("connected")
    act("messaged")
    assert act("undo")[1]["linkedin_messaged_at"] is None
    assert ids("sent") == [lead.id]
    act("messaged")
    assert act("undo")[1]["linkedin_at"]


def test_a_no_without_an_address_blocks_nobody_else(act, workspace, lead):
    assert act("not_interested")[0] == 400
    act("connected")
    assert act("not_interested")[1]["status"] == "not_interested"
    assert not workspace.do_not_contact.exists()
    assert act("undo")[1]["status"] == "lead"


def test_it_leaves_the_email_alone(act, ids, lead):
    Person.objects.update(email="bea@smile.test")
    QueueItem.objects.update(status="waiting", subject="Tests", body="Hi")
    assert act("connected")[1]["status"] == "waiting"
    assert ids("waiting") == [lead.id]
    act("sent")
    assert act("replied")[1]["status"] == "replied"
    assert act("undo")[1]["status"] == "sent"


def test_we_write_one_when_asked(api, path, workspace, fake_web, settings, lead):
    settings.OPENROUTER_API_KEY = "k"
    workspace.tone = "Dry"
    workspace.save()
    # A made-up number, then a note that is too long, then a good one.
    sent = fake_web.ai({**TEXTS, "message": "We helped 500 owners"}, {**TEXTS, "note": "x" * 201}, TEXTS)
    assert api("POST", f"{path}/linkedin/write")[0] == 503
    assert api("POST", f"{path}/linkedin/write")[1]["linkedin_message"] == TEXTS["message"]
    assert "Dry" in sent[0][0]["content"] and "Bea Lund, Owner at Smile" in sent[0][1]["content"]
    assert api("POST", f"{path}/linkedin/write")[0] == 400


def test_nobody_without_a_page_or_on_the_list(api, path, workspace, stranger, lead):
    assert stranger("PUT", f"{path}/linkedin", TEXTS)[0] == 404
    workspace.do_not_contact.create(value="smile.test")
    assert api("PUT", f"{path}/linkedin", TEXTS)[0] == 400
    workspace.do_not_contact.all().delete()
    Person.objects.update(linkedin="")
    assert api("PUT", f"{path}/linkedin", TEXTS)[0] == 400


def test_an_agent_writes_them(connected, api, path, workspace, lead):
    def save(**changes):
        return connected.call(
            "save_linkedin_notes", workspace=workspace.key, notes=[{"id": lead.id, **TEXTS, **changes}]
        )

    assert "40" in save(note="We cut hiring time by 40%")["results"][0]["why"]
    Fact.objects.create(workspace=workspace, kind="proof", text="Cuts hiring time by 40%")
    assert save(note="We cut hiring time by 40%")["saved"] == 1
    assert save()["saved"] == 1
    assert "200" in save(note="x" * 201)
    api("PUT", f"{path}/linkedin", {**TEXTS, "note": "Mine"})
    assert "changed this" in save()["results"][0]["why"]
    done = connected.call("record_outcome", workspace=workspace.key, id=lead.id, action="connected")
    assert done["status"] == "lead"
    row = connected.call("list_people", workspace=workspace.key, view="sent")["people"][0]
    assert (row["linkedin_note"], bool(row["linkedin_at"])) == ("Mine", True)
    asked = connected.call("check_before_writing", workspace=workspace.key, contacts=[{"website": "smile.test"}])
    assert asked["results"][0]["write"] == "ask first"
    connected.call("record_outcome", workspace=workspace.key, id=lead.id, action="replied")
    learned = connected.call("get_product", workspace=workspace.key)["learned"]
    assert learned["got_a_reply_on_linkedin"][0]["note"] == "Mine"
    assert learned["results"][0]["sent"] == 1


def test_an_agent_brings_a_page(connected, workspace):
    def save(page):
        people = [
            {"website": "smile.com", "email": "al@smile.com", "name": "Al Ek", "reason": "Hiring", "linkedin": page}
        ]
        return connected.call("save_people", workspace=workspace.key, people=people)

    assert isinstance(save("https://evil.test/linkedin.com/in/al"), str)
    answer = save("https://se.linkedin.com/in/al")
    assert "saved" in answer and answer["saved"] == 1, answer
    assert Person.objects.get().linkedin == "https://se.linkedin.com/in/al"
