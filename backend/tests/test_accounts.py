from apps.accounts.models import User
from apps.workspaces.models import Workspace


def test_signup_needs_only_a_website_and_logs_in(anyone, fake_web, django_capture_on_commit_callbacks):
    fake_web.add("https://shop.test/", "<title>Shop</title><p>We sell tea</p>")
    with django_capture_on_commit_callbacks(execute=True):
        status, me = anyone(
            "POST", "/signup", {"email": "New@shop.com", "password": "long-enough-pass", "website": "www.shop.test/x"}
        )
    assert status == 200
    assert me["email"] == "new@shop.com"
    assert me["workspaces"][0]["website"] == "shop.test"
    assert anyone("GET", "/me")[0] == 200
    assert Workspace.objects.get().reading == "done"


def test_signup_without_a_website_asks_instead(anyone):
    anyone("POST", "/signup", {"email": "a@b.co", "password": "long-enough-pass"})
    assert Workspace.objects.get().reading == "ask"


def test_a_bad_signup_leaves_nothing_behind(anyone):
    body = {"email": "a@b.co", "password": "long-enough-pass", "website": "nonsense"}
    assert anyone("POST", "/signup", body)[0] == 400
    assert anyone("POST", "/signup", body | {"website": "b.co", "password": "password"})[0] == 400
    assert not User.objects.exists()


def test_one_account_per_email(anyone, user):
    status, body = anyone("POST", "/signup", {"email": "ME@shop.com", "password": "long-enough-pass"})
    assert status == 400
    assert "Log in instead" in body["detail"]


def test_login_and_logout(anyone, user):
    assert anyone("POST", "/login", {"email": "me@shop.com", "password": "wrong"})[0] == 400
    assert anyone("POST", "/login", {"email": " Me@shop.com", "password": "long-enough-pass"})[0] == 200
    anyone("POST", "/logout")
    assert anyone("GET", "/me")[0] == 401


def test_password_guessing_is_stopped(anyone, user):
    for _ in range(10):
        anyone("POST", "/login", {"email": "me@shop.com", "password": "wrong"})
    assert anyone("POST", "/login", {"email": "me@shop.com", "password": "long-enough-pass"})[0] == 429
