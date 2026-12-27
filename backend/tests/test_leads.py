"""People we find for someone, whose address is looked for when they ask."""

import json

import pytest

from apps.accounts import usage
from apps.accounts.models import User
from apps.outreach import finder, icypeas, leads, services, tasks
from apps.outreach.models import Person, QueueItem


def person(number=1, **changes):
    return {
        "firstname": "Bea",
        "lastname": "Lund",
        "lastJobTitle": "Practice Manager",
        "lastCompanyName": f"Smile {number}",
        "lastCompanyWebsite": f"http://www.smile{number}.test/",
        "lastCompanyDescription": "A dental practice",
        "address": "Leeds, England, United Kingdom",
        "profileUrl": "https://www.linkedin.com/in/bea",
        "headline": "Making dentists less scary",
        "description": "I run 3 practices.",
        "lastCompanySize": 45,
        **changes,
    }


class FakeIcypeas:
    def __init__(self, web, monkeypatch):
        self.rows, self.total, self.asked = [person(1), person(2)], 100, []
        # By first name, for searches that shouldn't all find the same address.
        self.emails = None
        self.found = {
            "status": "FOUND",
            "results": {"emails": [{"email": "Bea@smile1.test", "certainty": "very_sure"}]},
        }
        monkeypatch.setattr(icypeas, "WAIT", 0)
        answers = {
            "find-people/count": lambda _: {"total": self.total},
            "find-people": lambda _: {"leads": self.rows},
            "email-search": lambda body: {"item": {"_id": body["firstname"], "status": "NONE"}},
            "bulk-single-searchs/read": lambda body: {"items": [self.search(body["id"])]},
        }
        for path, answer in answers.items():
            web.add(f"{icypeas.URL}/{path}", self.answer(path, answer))

    def search(self, name):
        if self.emails is None:
            return self.found
        email = self.emails.get(name, "")
        return {"status": "FOUND", "results": {"emails": [{"email": email, "certainty": "very_sure"}] if email else []}}

    def answer(self, path, get):
        def reply(request):
            assert request.headers["authorization"] == "ice"
            body = json.loads(request.content)
            self.asked.append((path, body))
            return json.dumps({"success": True, **get(body)})

        return reply

    def bodies(self, path):
        return [body for asked, body in self.asked if asked == path]


@pytest.fixture
def ice(fake_web, settings, monkeypatch, workspace):
    settings.ICYPEAS_API_KEY = "ice"
    workspace.audiences.create(name="Dental practices", role="Practice Manager", keywords=["dental practice"])
    return FakeIcypeas(fake_web, monkeypatch)


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}/outreach"


@pytest.fixture
def run(api, django_capture_on_commit_callbacks):
    def click(path, **body):
        with django_capture_on_commit_callbacks(execute=True):
            return api("POST", path, body)

    return click


@pytest.fixture
def paid(user):
    user.paid = True
    user.save()


def lead(workspace):
    found = {"name": "Bea Lund", "company": "Smile", "domain": "smile1.test", "from_icypeas": True}
    return QueueItem.objects.create(
        workspace=workspace, person=Person.objects.create(workspace=workspace, **found), status="lead"
    )


def test_a_new_account_gets_three_people_with_an_address_and_a_draft(api, path, workspace, ice, fake_web, settings):
    settings.OPENROUTER_API_KEY = "k"
    workspace.reading = "reading"
    workspace.save()
    workspace.facts.create(kind="pricing", text="$49 a month")
    plan = {"titles": ["Practice Manager"], "keywords": ["dental practice"], "countries": ["gb"], "min": 1, "max": 50}
    ice.rows = [
        person(1),
        person(1, firstname="Same", lastname="Company"),
        person(3, lastCompanyWebsite="https://www.linkedin.com/company/x"),
        person(4, firstname="", lastname=""),
        person(6, lastname="L."),
        *(person(n, firstname=f"P{n}", lastname="Lund") for n in range(10, 22)),
    ]
    # Whoever fits best has no address we can find. Three of the others do, and we stop asking after those.
    ice.emails = {"P10": "", "P11": "p11@smile11.test", "P12": "p12@smile12.test", "P13": "", "P19": "p19@smile19.test"}
    picks = {"picks": [*({"id": n, "reason": f"Fits {n}"} for n in range(2, 14)), {"id": 99}, "x", {"id": 2}]}
    drafts = [
        {"id": 1, "subject": "Your practice", "body": "Hi P11,\n\nIt is $49 a month.\n\nSam", "follow_up": "Still?"},
        {"id": 2, "subject": "Made up", "body": "We helped 500 practices."},
        {"id": 9, "subject": "Nobody", "body": "x"},
    ]
    sent = fake_web.ai(plan, picks, {"emails": drafts})
    tasks.find_first_people(workspace.id)
    asked = ice.bodies("find-people")[0]
    assert asked["query"]["currentCompany.location"] == {"include": ["GB"]} and asked["pagination"] == {"size": 40}
    assert "up to 15" in sent[1][0]["content"] and "P11 Lund, Practice Manager at Smile 11" in sent[2][1]["content"]
    page = api("GET", path)[1]
    rows = {i["name"]: (i["status"], i["email"], i["email_status"], i["reason"], i["subject"]) for i in page["items"]}
    assert rows == {
        "P11 Lund": ("waiting", "p11@smile11.test", "checked", "Fits 3", "Your practice"),
        "P12 Lund": ("waiting", "p12@smile12.test", "checked", "Fits 4", ""),
        "P19 Lund": ("waiting", "p19@smile19.test", "checked", "Fits 11", ""),
    }
    assert page["items"][0]["source_note"] and not page["items"][0]["email_hidden"]
    # 6 at once, twice: nobody is asked for after there are enough.
    assert len(ice.bodies("email-search")) == 12
    assert page["emails_left"] == 3 and "finds people once" in page["people_blocked"]
    # Once per account, whatever products they add.
    tasks.find_first_people(workspace.id)
    assert len(ice.bodies("find-people")) == 1


def test_with_too_few_addresses_the_best_of_the_others_fill_up(api, path, workspace, ice, fake_web):
    ice.rows = [person(n, firstname=f"P{n}", lastname="Lund") for n in range(1, 6)]
    ice.emails = {"P4": "p4@smile4.test"}
    assert leads.welcome(workspace) == 3
    rows = [(i["name"], i["status"], i["note"]) for i in api("GET", path)[1]["items"]]
    assert rows == [
        ("P4 Lund", "waiting", ""),
        ("P1 Lund", "no_email", "We couldn't find an address for P1 Lund."),
        ("P2 Lund", "no_email", "We couldn't find an address for P2 Lund."),
    ]


def test_a_search_with_few_matches_is_made_wider_before_we_pay(workspace, ice, fake_web, settings, run, path):
    settings.OPENROUTER_API_KEY = "k"
    fake_web.ai({"titles": ["Owner"], "keywords": ["dentist"], "countries": ["PT"], "min": 1, "max": 5}, {"picks": []})
    ice.total = 2
    run(f"{path}/people")
    (paid_for,) = ice.bodies("find-people")
    # But never beyond the countries they sell in.
    assert set(paid_for["query"]) == {"currentJobTitle", "currentCompany.keyword", "currentCompany.location"}


@pytest.fixture
def two(workspace, ice, settings):
    """A first audience that uses the product, and a second one that buys it."""
    settings.OPENROUTER_API_KEY = "k"
    return workspace.audiences.get(), workspace.audiences.create(name="Practice owners", role="Owner")


def test_the_audience_that_can_say_yes_is_searched(api, run, path, workspace, ice, fake_web, two):
    workspace.where = "Portugal"
    workspace.save()
    sent = fake_web.ai(
        {"audience": two[1].id, "titles": ["Owner"], "keywords": ["dental practice"]},
        {"picks": [{"id": 1, "reason": "Fits"}]},
    )
    run(f"{path}/people")
    assert all(f"{a.id}. {a.name}" in sent[0][1]["content"] for a in two)
    assert "SELLS IN: Portugal" in sent[0][1]["content"]
    page = api("GET", path)[1]
    assert [i["audience"] for i in page["items"]] == ["Practice owners"]
    # They see what we looked for, so they can correct it.
    assert "For Practice owners, we looked for Owner at companies that say dental practice." in page["people_note"]


def test_they_can_pick_the_audience(run, path, workspace, ice, fake_web, two, stranger):
    # Whatever the model would rather have.
    sent = fake_web.ai({"audience": None, "titles": ["Owner"], "keywords": ["dentist"]}, {"picks": [{"id": 1}]})
    assert run(f"{path}/people", audience=two[0].id)[0] == 200
    assert workspace.items.get().audience == two[0] and "They chose this audience" in sent[0][1]["content"]
    assert run(f"{path}/people", audience=999)[0] == 400


def test_what_they_told_us_beats_the_model(run, path, workspace, ice, fake_web, two):
    ice.total = 1
    two[0].for_work = False
    two[0].save()
    two[1].countries, two[1].size_max = ["DE", "AT"], 20
    two[1].save()
    sent = fake_web.ai(
        {
            "audience": two[0].id,
            "titles": ["Inhaber"],
            "keywords": ["Praxis"],
            "countries": ["US"],
            "min": 5,
            "max": 900,
        },
        {"picks": []},
    )
    run(f"{path}/people")
    query = ice.bodies("find-people")[0]["query"]
    assert query["currentCompany.location"] == {"include": ["DE", "AT"]}
    # A size they chose stays, however few match.
    assert query["currentCompany.headcount"] == {"<=": 20}
    assert f"{two[0].id}. " not in sent[0][1]["content"]


def test_when_nobody_buys_it_at_work_we_say_so_and_pay_nothing(api, run, path, ice, fake_web, two, user):
    fake_web.ai({"audience": None})
    run(f"{path}/people")
    page = api("GET", path)[1]
    assert "cold email probably isn't" in page["people_note"] and page["people_blocked"] == "" and not ice.asked


def test_searches_that_find_nobody_have_a_daily_limit(api, run, path, ice, settings, monkeypatch):
    monkeypatch.setattr(leads, "SEARCHES_A_DAY", 1)
    ice.rows = []
    run(f"{path}/people")
    run(f"{path}/people")
    assert "Try again tomorrow" in api("GET", path)[1]["people_note"] and len(ice.bodies("find-people")) == 1


def test_a_search_that_finds_nobody_is_given_back(api, run, path, ice, user):
    ice.rows = []
    assert run(f"{path}/people")[0] == 200
    page = api("GET", path)[1]
    assert "Nobody new" in page["people_note"] and page["people_blocked"] == "" and not page["finding_people"]
    user.paid = True
    user.save()
    run(f"{path}/people")
    assert usage.used(user) == 0
    ice.rows = [person(1)]
    run(f"{path}/people")
    assert usage.used(user) == 2
    # Those they have are left out of the next one.
    run(f"{path}/people")
    assert ice.bodies("find-people")[-1]["query"]["currentCompanyWebsite"] == {"exclude": ["smile1.test"]}


@pytest.mark.parametrize("pays", [False, True])
def test_a_lost_search_ends_and_is_given_back_once(api, path, workspace, ice, user, monkeypatch, pays):
    user.paid = pays
    user.save()
    # Nobody picks the task up.
    assert api("POST", f"{path}/people", {})[0] == 200
    assert api("GET", path)[1]["finding_people"]
    now = leads.time.time()
    monkeypatch.setattr(leads.time, "time", lambda: now + leads.LOST_AFTER + 1)
    for _ in range(2):
        page = api("GET", path)[1]
        assert not page["finding_people"] and "too long" in page["people_note"] and page["people_blocked"] == ""
    assert usage.used(user) == 0


def test_the_free_plan_gets_a_few_emails(api, run, path, workspace, ice, user, settings):
    settings.FREE_EMAILS = 1
    item = lead(workspace)
    ice.found = {"status": "NOT_FOUND", "results": {"emails": []}}
    run(f"{path}/{item.id}/find")
    page = api("GET", path)[1]
    assert (page["items"][0]["status"], page["emails_left"]) == ("no_email", 1)
    assert page["items"][0]["note"] == "We couldn't find an address for Bea Lund."
    ice.found = {"status": "FOUND", "results": {"emails": [{"email": "Bea@smile1.test", "certainty": "very_sure"}]}}
    run(f"{path}/{item.id}/find")
    page = api("GET", path)[1]
    row = page["items"][0]
    assert row["note"] == ""
    assert (row["status"], row["email"], row["email_status"]) == ("waiting", "bea@smile1.test", "checked")
    assert "Icypeas" in row["source_note"] and page["emails_left"] == 0
    other = Person.objects.create(workspace=workspace, name="Al Bo", domain="b.test", company="B", from_icypeas=True)
    second = QueueItem.objects.create(workspace=workspace, person=other, status="lead")
    status, body = run(f"{path}/{second.id}/find")
    assert status == 429 and "1 free emails" in body["detail"]
    assert len(ice.bodies("email-search")) == 2


def test_two_clicks_look_once(api, path, workspace, ice, paid, user):
    item = lead(workspace)
    assert api("POST", f"{path}/{item.id}/find")[0] == 200
    assert api("POST", f"{path}/{item.id}/find")[0] == 400
    assert usage.used(user) == 2


@pytest.mark.parametrize(
    "site,email,status,credits",
    [
        ("bea@smile1.test", "bea@smile1.test", "published", 2),
        # A colleague's address isn't hers, and the shared inbox costs nothing.
        ("tom@smile1.test", "", "", 0),
        ("info@smile1.test", "info@smile1.test", "published", 0),
    ],
)
def test_their_website_is_read_first(run, path, workspace, ice, paid, user, fake_web, site, email, status, credits):
    ice.found = {"status": "NOT_FOUND"}
    fake_web.mail()
    fake_web.add("https://smile1.test/", f'<a href="mailto:{site}">x</a>')
    item = lead(workspace)
    run(f"{path}/{item.id}/find")
    found = Person.objects.get()
    assert (found.email, found.email_status, usage.used(user)) == (email, status, credits)
    assert found.name == "Bea Lund"


def test_an_unsure_address_is_checked_before_we_send(run, path, workspace, ice, paid):
    ice.found["results"]["emails"][0]["certainty"] = "probable"
    run(f"{path}/{lead(workspace).id}/find")
    assert Person.objects.get().email_status == "guess"


def test_who_was_blocked_is_never_kept(run, path, workspace, ice, paid, user):
    item = lead(workspace)
    workspace.do_not_contact.create(value="bea@smile1.test")
    run(f"{path}/{item.id}/find")
    item.refresh_from_db()
    assert item.status == "skipped" and Person.objects.get().email == "" and usage.used(user) == 0


def test_when_icypeas_is_down_nothing_is_taken(api, run, path, workspace, ice, fake_web, paid, user):
    fake_web.add(f"{icypeas.URL}/email-search", json={"success": False})
    fake_web.add(f"{icypeas.URL}/find-people", json={"success": False})
    item = lead(workspace)
    run(f"{path}/{item.id}/find")
    run(f"{path}/people")
    page = api("GET", path)[1]
    assert "isn't working" in page["items"][0]["note"] and "isn't working" in page["people_note"]
    assert usage.used(user) == 0


def test_a_failed_welcome_can_be_tried_again(workspace, ice, fake_web, user):
    fake_web.add(f"{icypeas.URL}/find-people", json={"success": False})
    assert leads.welcome(workspace) == 0
    assert User.objects.get().leads_at is None


def test_skipping_a_lead_and_taking_it_back(api, path, workspace):
    item = lead(workspace)
    for action, status in (("skip", "skipped"), ("undo", "lead")):
        assert api("POST", f"{path}/{item.id}/outcome", {"action": action})[1]["status"] == status
    assert api("POST", f"{path}/{item.id}/outcome", {"action": "sent"})[0] == 400


def test_strangers_cannot_use_them(stranger, path, workspace, ice):
    item = lead(workspace)
    assert [stranger("POST", f"{path}/{end}", {})[0] for end in ("people", f"{item.id}/find")] == [404, 404]


def test_an_agent_finds_people_and_their_emails(connected, workspace, ice, paid, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        connected.call("find_people", workspace=workspace.key)
    people = connected.call("list_people", workspace=workspace.key)["people"]
    assert {p["status"] for p in people} == {"lead"}
    first = next(p for p in people if p["domain"] == "smile1.test")
    with django_capture_on_commit_callbacks(execute=True):
        answer = connected.call("find_emails", workspace=workspace.key, ids=[first["id"], 999])
    assert [r["status"] for r in answer["results"]] == ["saved", "not_saved"]
    assert answer["credits_this_month"]["used"] == 4
    people = connected.call("list_people", workspace=workspace.key)["people"]
    assert next(p for p in people if p["id"] == first["id"])["email"] == "bea@smile1.test"


@pytest.mark.parametrize(
    ("last", "name"),
    [
        ("Hon P.Eng. CSM", "Bea Hon"),
        ("Hon, PhD", "Bea Hon"),
        ("VAN DAM", "Bea VAN DAM"),
        ("de la Cruz", "Bea de la Cruz"),
    ],
)
def test_titles_are_no_part_of_a_name(last, name):
    assert leads.person_of(person(lastname=last))["name"] == name


def test_what_they_dont_know_is_left_out():
    kept = leads.person_of(
        person(lastCompanySize=-1, headline="Practice Manager", profileUrl="https://evil.test/linkedin.com")
    )
    assert (kept["company_size"], kept["headline"], kept["linkedin"]) == (None, "", "")


def test_linkedin_stays_when_their_website_has_the_address(workspace):
    saved = Person.objects.create(
        workspace=workspace, name="Bea Lund", domain="smile1.test", linkedin="https://www.linkedin.com/in/bea"
    )
    tasks.save_found(
        saved, finder.Found(email="bea@smile1.test", status="published", source_url="https://smile1.test/us")
    )
    saved.refresh_from_db()
    assert (saved.linkedin, saved.source_url) == ("https://www.linkedin.com/in/bea", "https://smile1.test/us")


@pytest.mark.parametrize(
    "published, email, status, note",
    [
        (["alan@order.test"], "", "no_email", "couldn't find an address for Marta Lindqvist"),
        (["alan@order.test", "hello@order.test"], "hello@order.test", "waiting", "This is the company's"),
        (["alan@order.test", "marta@order.test"], "marta@order.test", "waiting", ""),
    ],
)
def test_on_the_free_plan_a_colleagues_address_isnt_theirs(workspace, fake_web, published, email, status, note):
    fake_web.add("https://order.test/", "".join(f'<a href="mailto:{e}">x</a>' for e in published))
    fake_web.mail()
    item = services.add_person(workspace, "order.test", "", {"name": "Marta Lindqvist"})
    tasks.find_address(item.id)
    item = QueueItem.objects.select_related("person").get(pk=item.id)
    assert (item.person.email, item.status) == (email, status)
    assert note in item.note


@pytest.fixture
def look_up(workspace, user, fake_web, settings):
    """Their agent saves Al Ek, with these addresses on the company's site and these answers from Reoon."""

    def look_up(*published, verdicts=(), own_key=True):
        settings.REOON_API_KEY = "ours"
        if own_key:
            user.api_keys.create(service="reoon", value="theirs")
        page = "<p>Founded by Jane Doe.</p>" + "".join(f'<a href="mailto:{e}">x</a>' for e in published)
        fake_web.add("https://order.test/", page)
        fake_web.mail()
        fake_web.reoon(*verdicts)
        item = services.add_person(workspace, "order.test", "", {"name": "Ál Ek"})
        tasks.find_address(item.id)
        return QueueItem.objects.select_related("person").get(pk=item.id)

    return look_up


def test_with_their_own_reoon_key_the_named_persons_address_is_guessed(look_up, fake_web):
    # Not Jane's, who the site names, and a colleague's address doesn't stop the search.
    item = look_up("alan@order.test", "support@order.test", verdicts=("invalid", "safe"))
    assert (item.person.name, item.person.email, item.person.email_status) == ("Ál Ek", "al.ek@order.test", "checked")
    assert (item.status, item.note, len(fake_web.called("/verify"))) == ("waiting", "", 2)
    assert not fake_web.called("jane") and all("key=theirs" in call for call in fake_web.called("/verify"))


def test_an_unconfirmed_guess_is_never_saved(look_up):
    item = look_up("alan@order.test", "support@order.test", verdicts=("catch_all",))
    assert (item.person.email, item.person.email_status) == ("support@order.test", "published")
    assert "won't confirm" in item.note


def test_nothing_is_guessed_on_the_free_plan_without_a_key(look_up, fake_web):
    item = look_up("support@order.test", own_key=False)
    assert item.person.email == "support@order.test" and "This is the company's" in item.note
    assert not fake_web.called("reoon")


def test_on_the_paid_plan_a_confirmed_guess_saves_an_icypeas_search(look_up, ice, user, fake_web):
    user.paid = True
    user.save()
    item = look_up("support@order.test", verdicts=("safe",), own_key=False)
    assert (item.person.email, item.person.from_icypeas) == ("al@order.test", False)
    assert not ice.asked and usage.used(user) == usage.price("email")
