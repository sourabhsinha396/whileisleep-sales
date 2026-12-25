import pytest

from apps.outreach import finder
from apps.outreach.models import GuessTally

HOME = """<title>Shop</title><meta name="description" content="Sells tea &amp; cups">
<a href="/about">About</a><a href="https://x.com/shop/about">X</a><p>Built by Jane Doe in Pune.</p>
<a href="mailto:hello@shop.test">Email</a><a href="mailto:jane.doe@gmail.com">me</a><img src="logo@2x.png">"""


@pytest.fixture
def site(fake_web, db):
    fake_web.add("https://shop.test/", HOME)
    fake_web.mail()
    return fake_web


def test_finds_a_published_address_and_the_founder(site):
    found = finder.find("shop.test")
    assert (found.name, found.email, found.status) == ("Jane Doe", "hello@shop.test", "published")
    assert found.about == "Sells tea & cups"
    assert found.source_url == "https://shop.test"
    assert found.guesses == ["jane@shop.test", "jane.doe@shop.test"]


def test_a_persons_address_wins_and_costs_no_check(site):
    site.add("https://shop.test/about", '<a href="mailto:jane@shop.test">Jane</a>')
    found = finder.find("shop.test", "key")
    assert (found.email, found.source_url) == ("jane@shop.test", "https://shop.test/about")
    assert not site.called("reoon")


def test_reoon_confirms_the_second_guess(site):
    site.reoon("invalid", "valid")
    found = finder.find("shop.test", "key")
    assert (found.email, found.status) == ("jane.doe@shop.test", "checked")
    tally = GuessTally.objects.get()
    assert (tally.lookups, tally.checks, tally.confirmed) == (1, 2, 1)


def test_a_domain_that_accepts_anything_stops_the_checks(site):
    site.reoon("catch_all")
    found = finder.find("shop.test", "key")
    assert found.email == "hello@shop.test"
    assert "won't confirm" in found.note
    tally = GuessTally.objects.get()
    assert (tally.lookups, tally.checks, tally.confirmed) == (1, 1, 0)


def test_only_the_free_daily_checks_are_used(site):
    site.reoon(credits=0)
    found = finder.find("shop.test", "key")
    assert not site.called("/verify")
    assert "enough addresses" in found.note


def test_a_domain_without_mail_gets_no_address(site):
    site.mail(works=False)
    found = finder.find("shop.test")
    assert found.email == ""
    assert "doesn't receive email" in found.note


def test_a_site_that_is_down(site):
    assert not finder.find("gone.test").readable


@pytest.mark.parametrize("name", ["Jane Doe", "Yogesh", "Mary-Jane O'Neil", "José Álvarez"])
def test_real_names(name):
    assert finder.is_name(name, "shop.test")


@pytest.mark.parametrize(
    "name", ["SaaS", "AI", "Fruit Basket Labs", "River Edge Ventures", "Bengaluru, Karnataka, India", "Sente", ""]
)
def test_things_that_are_not_names(name):
    assert not finder.is_name(name, "app.sente.finance")
