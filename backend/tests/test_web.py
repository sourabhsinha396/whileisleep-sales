import pytest

from config import encryption, outbound, web


@pytest.mark.parametrize(
    "typed,domain",
    [
        ("https://www.Shop.com/x?y=1", "shop.com"),
        ("shop.com", "shop.com"),
        (" blog.shop.co.uk/ ", "blog.shop.co.uk"),
        ("localhost", ""),
        ("127.0.0.1", ""),
        ("http://[::1]/", ""),
        ("http://[bad", ""),
        ("not a site", ""),
        ("", ""),
    ],
)
def test_domain_of(typed, domain):
    assert web.domain_of(typed) == domain


def test_a_site_on_our_own_network_is_not_read(monkeypatch, fake_web):
    monkeypatch.setattr(outbound, "resolve", lambda host, port: ["10.0.0.5"])
    fake_web.add("https://inside.test/", "secret")
    assert web.read("https://inside.test") is None
    assert fake_web.calls == []


def test_a_redirect_into_our_network_is_not_followed(monkeypatch, fake_web):
    monkeypatch.setattr(outbound, "resolve", lambda host, port: ["10.0.0.5" if host == "inside.test" else "8.8.8.8"])
    fake_web.add("https://shop.test/", status=302, headers={"location": "http://inside.test/"})
    fake_web.add("http://inside.test/", "secret")
    assert web.read("https://shop.test") is None
    assert not fake_web.called("inside.test")


def test_redirects_are_followed_and_end(fake_web):
    fake_web.add("https://shop.test/", status=301, headers={"location": "https://www.shop.test/home"})
    fake_web.add("https://www.shop.test/home", "hi")
    assert web.read("https://shop.test").html == "hi"
    fake_web.add("https://loop.test/", status=302, headers={"location": "/"})
    assert web.read("https://loop.test") is None


def test_encryption_round_trip():
    stored = encryption.encrypt("my-key")
    assert "my-key" not in stored
    assert encryption.decrypt(stored) == "my-key"
