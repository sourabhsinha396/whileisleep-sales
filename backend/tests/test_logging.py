"""What someone who runs the site finds in `docker compose logs`, and what must never be there."""

import io
import logging

import pytest
from django.test import Client

from apps.accounts import apis
from apps.outreach import finder


@pytest.fixture
def log():
    """What is written to the console."""
    written = io.StringIO()
    # Pytest adds others, of its own kinds.
    (handler,) = [h for h in logging.getLogger("django").handlers if type(h) is logging.StreamHandler]
    before = handler.setStream(written)
    yield written
    handler.setStream(before)


def test_a_crash_is_written_down_and_a_missing_page_is_not(db, log, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("the cause")

    monkeypatch.setattr(apis, "authenticate", broken)
    client = Client(raise_request_exception=False)
    login = {"email": "a@b.com", "password": "their-password"}
    assert client.post("/api/login", login, content_type="application/json").status_code == 500
    assert "Traceback" in log.getvalue() and "RuntimeError: the cause" in log.getvalue()
    assert "their-password" not in log.getvalue()
    log.truncate(0)
    assert client.get("/wp-admin.php").status_code == 404 and not log.getvalue().strip("\0")


def test_no_key_is_written_down(fake_web, caplog):
    fake_web.reoon("safe")
    # As the worker runs.
    caplog.set_level(logging.INFO)
    finder.reoon("verify", "a-secret-key", email="a@b.com")
    assert "a-secret-key" not in caplog.text
