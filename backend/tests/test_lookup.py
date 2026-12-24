"""What an agent asks about companies it chose itself."""

import pytest

from apps.accounts import usage
from apps.outreach.models import DoNotContact, Outcome, Person, QueueItem
from apps.workspaces.models import Workspace

from .test_leads import ice, person  # noqa: F401


@pytest.fixture
def paid(user):
    user.paid = True
    user.save()
    return user


@pytest.fixture
def ask(connected, workspace):
    def ask(*companies, titles=("Founder",)):
        rows = [{"website": website, "company": name} for website, name in companies]
        return connected.call("find_people_at", workspace=workspace.key, companies=rows, titles=list(titles))

    return ask


def test_it_says_who_works_there_and_saves_nobody(ask, ice, paid):  # noqa: F811
    ice.rows = [person(1)]
    answer = ask(("https://smile1.test/about", "Smile 1"))
    (company,) = answer["companies"]
    assert company["people"] == [
        {
            "name": "Bea Lund", "role": "Practice Manager", "country": "United Kingdom",
            "linkedin": "https://www.linkedin.com/in/bea", "headline": "Making dentists less scary",
            "bio": "I run 3 practices.", "company_size": 45,
        }
    ]  # fmt: skip
    assert answer["credits_this_month"]["used"] == 1 and not QueueItem.objects.exists()
    (body,) = ice.bodies("find-people")
    assert body["query"] == {
        "currentCompanyWebsite": {"include": ["smile1.test"]}, "currentJobTitle": {"include": ["Founder"]},
        "currentCompanyName": {"include": ["Smile 1"]},
    }  # fmt: skip


def test_customers_who_use_a_companys_address_dont_work_there(ask, ice, paid):  # noqa: F811
    ice.rows = [
        person(lastCompanyName="Tribeca", lastCompanyWebsite="https://cal.test/tribeca/30min"),
        person(lastCompanyName="Acme", lastCompanyWebsite="https://acme.cal.test/"),
    ]
    answer = ask(("cal.test", "Cal"))
    assert answer["companies"][0]["people"] == [] and "job titles" in answer["companies"][0]["note"]
    # Finding nobody is free.
    assert usage.used(paid) == 0
    ice.rows = [person(lastCompanyName="Cal, Inc.", lastCompanyWebsite="https://jobs.cal.test/open")]
    assert ask(("cal.test", "Cal"))["companies"][0]["people"]


def test_nobody_is_looked_up_who_said_no(ask, ice, paid, workspace):  # noqa: F811
    DoNotContact.objects.create(workspace=workspace, value="smile1.test")
    answer = ask(("smile1.test", "Smile 1"), ("linkedin.com/company/x", "Xy"))
    assert [c["people"] for c in answer["companies"]] == [[], []] and not ice.asked
    assert usage.used(paid) == 0


def test_looking_people_up_is_for_the_paid_plans(ask, ice, paid, settings):  # noqa: F811
    paid.paid = False
    paid.save()
    assert "paid plans" in ask(("smile1.test", "Smile 1")) and not ice.asked
    paid.paid = True
    paid.save()
    settings.CREDITS_PER_MONTH = 0
    assert "credits" in ask(("smile1.test", "Smile 1")) and not ice.asked


def test_the_first_email_says_where_a_name_came_from(connected, ask, ice, paid, workspace):  # noqa: F811
    ice.rows = [person(lastCompanyWebsite="https://smile1.com")]
    ask(("smile1.com", "Smile 1"))
    people = [
        {
            "website": "smile1.com",
            "name": "Bea Lund",
            "reason": "New clinic",
            "email": "bea@smile1.com",
            "subject": "45 people",
            "body": "Hi Bea, 3 practices is a lot.",
        },
        {"website": "other.com", "name": "Al Ek", "reason": "Hiring", "email": "al@other.com"},
    ]
    assert connected.call("save_people", workspace=workspace.key, people=people)["saved"] == 2
    ours, theirs = Person.objects.order_by("id")
    assert ours.from_icypeas and not theirs.from_icypeas
    # And what we know of them is kept, for the page and for later chats.
    listed = {p["name"]: p for p in connected.call("list_people", workspace=workspace.key)["people"]}
    bea = listed["Bea Lund"]
    assert (bea["linkedin"], bea["company_size"]) == ("https://www.linkedin.com/in/bea", 45)
    assert (bea["headline"], bea["bio"]) == ("Making dentists less scary", "I run 3 practices.")
    assert bea["role"] == "Practice Manager" and bea["country"] == "United Kingdom"
    assert (listed["Al Ek"]["linkedin"], listed["Al Ek"]["company_size"]) == ("", None)


def test_it_remembers_who_was_written_to(connected, workspace, user, shared):
    def check(**contact):
        return connected.call("check_before_writing", workspace=workspace.key, contacts=[contact])["results"][0]

    assert check(website="hirely.com")["write"] == "yes"
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"))
    assert (check(website="hirely.com")["write"], check(website="hirely.com")["before"][0]["id"]) == ("yes", item.id)
    QueueItem.objects.update(status="sent")
    Outcome.objects.create(item=item, action="sent")
    seen = check(website="https://www.hirely.com/jobs")
    assert seen["write"] == "ask first" and seen["before"][0]["last_written"]
    DoNotContact.objects.create(workspace=workspace, value="anna@hirely.com")
    assert check(email="Anna@hirely.com")["write"] == "no"
    assert check(website="nope")["status"] == "not_saved"


def test_another_product_counts_only_when_the_agent_may_see_it(connected, workspace, user, shared):
    second = Workspace.objects.create(owner=user, name="Second", website="second.test")
    QueueItem.objects.create(workspace=second, person=shared("hirely.test"), status="replied")

    def check():
        contacts = [{"website": "hirely.test"}]
        return connected.call("check_before_writing", workspace=workspace.key, contacts=contacts)["results"][0]

    assert check()["write"] == "yes" and check()["before"] == []
    user.connections.get().workspaces.add(second)
    assert check()["write"] == "ask first" and check()["before"][0]["product"] == "Second"


def test_whether_an_address_exists(connected, workspace, paid, fake_web, settings):
    def address(email):
        contacts = [{"email": email}]
        return connected.call("check_before_writing", workspace=workspace.key, contacts=contacts)["results"][0][
            "address"
        ]

    fake_web.mail(works=False)
    assert address("a@smile.org") == "doesn't exist"
    fake_web.mail()
    settings.REOON_API_KEY = ""
    assert address("a@smile.org") == "not checked" and usage.used(paid) == 0
    settings.REOON_API_KEY = "r"
    fake_web.reoon("safe", "invalid", "catch_all")
    assert [address("a@smile.org") for _ in range(3)] == ["exists", "doesn't exist", "can't tell"]
    assert usage.used(paid) == 3


def test_an_agent_can_read_how_to_connect(anyone, agent):
    for path in ("/llms.txt", "/skill.md"):
        page = agent.http.get(path)
        text = page.content.decode()
        assert page.status_code == 200 and "https://sales.test/mcp" in text and "{" not in text
    assert "- `check_before_writing`: " in agent.http.get("/llms.txt").content.decode()
    assert text.startswith("---\nname: whileisleep-sales\ndescription: ")
