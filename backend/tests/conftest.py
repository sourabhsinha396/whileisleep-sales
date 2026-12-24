import base64
import hashlib
import json as jsonlib
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from django.core.cache import cache
from django.test import Client

from apps.accounts.models import User
from apps.outreach.models import Person
from apps.workspaces.models import Workspace
from config import outbound, web


class FakeWeb:
    """Answers every outgoing request from a table of host and path. Anything else is a 404."""

    def __init__(self):
        self.routes, self.calls = {}, []

    @staticmethod
    def key(host, path):
        return f"{host}{path.rstrip('/') or '/'}"

    def add(self, url, body="", status=200, json=None, headers=None):
        u = httpx.URL(url)
        kind = "text/html; charset=utf-8"
        if json is not None:
            body, kind = jsonlib.dumps(json), "application/json"
        self.routes[self.key(u.host, u.path)] = (status, body, {"content-type": kind, **(headers or {})})

    def called(self, part):
        return [call for call in self.calls if part in call]

    def handler(self, request):
        # Pages are requested by address, with the real host in the header.
        host = request.headers["host"]
        self.calls.append(f"{host}{request.url.raw_path.decode()}")
        status, body, headers = self.routes.get(self.key(host, request.url.path), (404, "not found", {}))
        if callable(body):
            body = body(request)
        return httpx.Response(status, content=body, headers=headers)

    def mail(self, works=True):
        self.add("https://dns.google/resolve", json={"Answer": [{"data": "1 mx.test."}]} if works else {})

    def ai(self, *answers):
        """What the model says, one answer per call. Returns the list of what it was sent."""
        left, sent = list(answers), []

        def answer(request):
            sent.append(jsonlib.loads(request.content)["messages"])
            content = left.pop(0)
            text = content if isinstance(content, str) else jsonlib.dumps(content)
            return jsonlib.dumps({"choices": [{"message": {"content": text}}]})

        self.add("https://openrouter.ai/api/v1/chat/completions", answer)
        return sent

    def reoon(self, *verdicts, credits=5):
        left = list(verdicts)
        self.add(
            "https://emailverifier.reoon.com/api/v1/check-account-balance/", json={"remaining_daily_credits": credits}
        )
        self.add("https://emailverifier.reoon.com/api/v1/verify/", lambda _: jsonlib.dumps({"status": left.pop(0)}))


@pytest.fixture(autouse=True)
def fake_web(monkeypatch):
    """No test can reach the internet."""
    fake = FakeWeb()
    monkeypatch.setattr(web, "transport", httpx.MockTransport(fake.handler))
    monkeypatch.setattr(outbound, "resolve", lambda host, port: ["93.184.216.34"])
    cache.clear()
    return fake


@pytest.fixture
def user(db):
    return User.objects.create_user("me@shop.com", "long-enough-pass")


@pytest.fixture
def workspace(user):
    return Workspace.objects.create(
        owner=user, name="Tests4Hire", website="tests4hire.com", reading="done", sender_name="Sam", about="Hiring tests"
    )


class Api:
    """The API as one signed-in browser."""

    def __init__(self, user=None):
        self.client = Client()
        if user:
            self.client.force_login(user)

    def __call__(self, method, path, body=None):
        response = self.client.generic(
            method, f"/api{path}", jsonlib.dumps(body) if body is not None else "", content_type="application/json"
        )
        return response.status_code, response.json()


@pytest.fixture
def api(user):
    return Api(user)


@pytest.fixture
def anyone(db):
    return Api()


@pytest.fixture
def stranger(db):
    return Api(User.objects.create_user("other@else.com", "long-enough-pass"))


@pytest.fixture
def shared():
    def make(domain, about="Hiring platform for engineering teams", **fields):
        known = {"email": f"anna@{domain}", "email_status": "published", "source_url": f"https://{domain}/about"}
        fields = {"company": domain.split(".")[0].title(), "about": about} | known | fields
        return Person.objects.create(domain=domain, **fields)

    return make


# An agent that signed in

CALLBACK = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "v" * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()
MODERN = "2026-07-28"


class Agent:
    """A program that signs in and calls tools, as Claude would."""

    def __init__(self):
        self.http, self.token = Client(), ""

    def register(self, *uris):
        body = {"client_name": "Claude", "redirect_uris": list(uris or [CALLBACK])}
        response = self.http.post("/oauth/register", jsonlib.dumps(body), content_type="application/json")
        return response.status_code, response.json()

    def ask(self, **changes):
        return {
            "client_id": self.register()[1]["client_id"], "redirect_uri": CALLBACK, "response_type": "code",
            "code_challenge": CHALLENGE, "code_challenge_method": "S256", "resource": "https://sales.test/mcp",
            "state": "s1", **changes,
        }  # fmt: skip

    def trade(self, **data):
        response = self.http.post("/oauth/token", data)
        return response.status_code, response.json()

    def rpc(self, method, params=None, headers=None, **more):
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}, **more}
        if self.token:
            headers = {"Authorization": f"Bearer {self.token}", **(headers or {})}
        return self.http.post("/mcp", jsonlib.dumps(body), content_type="application/json", headers=headers or {})

    def call(self, tool, **arguments):
        result = self.rpc("tools/call", {"name": tool, "arguments": arguments}).json()["result"]
        text = result["content"][0]["text"]
        return text if result["isError"] else jsonlib.loads(text)


def code_from(url):
    return parse_qs(urlsplit(url).query)["code"][0]


@pytest.fixture
def agent(db):
    return Agent()


@pytest.fixture
def connected(agent, api, workspace):
    asked = agent.ask()
    url = api("POST", "/connect/allow", {**asked, "workspaces": [workspace.key]})[1]["url"]
    _, tokens = agent.trade(
        grant_type="authorization_code", code=code_from(url), client_id=asked["client_id"], redirect_uri=CALLBACK,
        code_verifier=VERIFIER, resource="https://sales.test/mcp",
    )  # fmt: skip
    agent.token, agent.refresh, agent.client_id = tokens["access_token"], tokens["refresh_token"], asked["client_id"]
    return agent
