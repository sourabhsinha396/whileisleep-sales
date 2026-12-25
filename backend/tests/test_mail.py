import json
import re

import pytest

from apps.accounts.links import confirm_token, reset_token
from apps.accounts.models import User
from apps.agents.models import Connection
from config import mail

BREVO = "https://api.brevo.com/v3/smtp/email"
NEW = "another-long-pass"


@pytest.fixture
def inbox(fake_web):
    """What Brevo was asked to send."""
    sent = []

    def answer(request):
        sent.append(json.loads(request.content) | {"key": request.headers["api-key"]})
        return "{}"

    fake_web.add(BREVO, answer, status=201)
    return sent


@pytest.fixture
def then(django_capture_on_commit_callbacks):
    """Makes the call, then runs the jobs it started."""

    def run(caller, *args):
        with django_capture_on_commit_callbacks(execute=True):
            return caller(*args)

    return run


def token_in(message):
    return re.search(r"token=(\S+)", message["textContent"])[1]


def test_nobody_has_to_confirm_their_email(anyone, inbox, then):
    status, me = then(anyone, "POST", "/signup", {"email": "new@shop.com", "password": NEW})
    assert (status, me["confirm_email"], inbox) == (200, False, [])


def test_signing_up_can_ask_to_confirm_the_email(anyone, inbox, then, settings):
    settings.CONFIRM_EMAILS = True
    _, me = then(anyone, "POST", "/signup", {"email": "New@shop.com", "password": NEW})
    assert me["confirm_email"]
    assert (inbox[0]["to"], inbox[0]["key"]) == ([{"email": "new@shop.com"}], "test-key")
    assert "https://sales.test/confirm-email?token=" in inbox[0]["htmlContent"]
    body = {"token": token_in(inbox[0])}
    assert anyone("POST", "/confirm-email", body)[0] == 200
    assert anyone("POST", "/confirm-email", body)[0] == 200
    assert not anyone("GET", "/me")[1]["confirm_email"]


def test_a_confirmation_only_counts_for_its_own_address(anyone, user):
    token = confirm_token(user)
    User.objects.update(email="moved@shop.com")
    assert anyone("POST", "/confirm-email", {"token": token})[0] == 400
    assert anyone("POST", "/confirm-email", {"token": "nonsense"})[0] == 400
    assert User.objects.get().email_confirmed_at is None


def test_the_confirmation_can_be_sent_again_a_few_times(api, inbox, then):
    codes = [then(api, "POST", "/confirm-email/send")[0] for _ in range(4)]
    assert (codes, len(inbox)) == ([200, 200, 200, 429], 3)


def test_a_forgotten_password(anyone, api, user, inbox, then):
    Connection.objects.create(user=user, client_id="c1", name="Claude")
    assert then(anyone, "POST", "/forgot-password", {"email": " ME@shop.com"})[0] == 200
    body = {"token": token_in(inbox[0]), "password": NEW}
    assert anyone("POST", "/reset-password", body | {"password": "short"})[0] == 400
    status, me = anyone("POST", "/reset-password", body)
    assert (status, me["email"], me["confirm_email"]) == (200, "me@shop.com", False)
    assert anyone("GET", "/me")[0] == 200
    # Every other login ends, and agents have to be let in again.
    assert api("GET", "/me")[0] == 401
    assert not Connection.objects.exists()
    assert anyone("POST", "/reset-password", body)[0] == 400
    assert anyone("POST", "/login", {"email": "me@shop.com", "password": NEW})[0] == 200


def test_a_reset_link_ends_after_an_hour_and_is_one_persons(anyone, user, stranger, settings):
    token = reset_token(user)
    other = User.objects.exclude(pk=user.pk).get()
    for bad in (f"{other.pk}-{token.split('-', 1)[1]}", "x", "", "99999-a-b"):
        assert anyone("POST", "/reset-password", {"token": bad, "password": NEW})[0] == 400
    settings.PASSWORD_RESET_TIMEOUT = -1
    assert anyone("POST", "/reset-password", {"token": token, "password": NEW})[0] == 400


def test_nobody_learns_who_has_an_account(anyone, user, inbox, then):
    known = then(anyone, "POST", "/forgot-password", {"email": "me@shop.com"})
    unknown = then(anyone, "POST", "/forgot-password", {"email": "nobody@shop.com"})
    assert known == unknown
    assert len(inbox) == 1
    for _ in range(5):
        assert then(anyone, "POST", "/forgot-password", {"email": "me@shop.com"}) == known
    assert len(inbox) == 3


def test_without_brevo_it_says_so(anyone, api, settings, inbox, then):
    settings.MAIL_ENABLED, settings.CONFIRM_EMAILS = False, True
    assert anyone("POST", "/forgot-password", {"email": "me@shop.com"})[0] == 503
    assert not api("GET", "/me")[1]["confirm_email"]
    assert then(anyone, "POST", "/signup", {"email": "a@b.co", "password": NEW})[0] == 200
    assert inbox == []


@pytest.mark.parametrize(("status", "retried"), [(500, True), (429, True), (401, False)])
def test_only_what_may_pass_is_tried_again(fake_web, status, retried):
    fake_web.add(BREVO, "{}", status=status)
    message = mail.Mail("a@b.co", "Hi", ["<b>"], ("Go", "https://sales.test/?a=1&b=2"), "Bye")
    if retried:
        with pytest.raises(mail.NotSent):
            mail.send(message)
    else:
        mail.send(message)
    assert "&lt;b&gt;" in message.html()
