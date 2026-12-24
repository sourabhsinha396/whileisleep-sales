import pytest
from django.utils import timezone

from apps.agents.models import Connection
from apps.outreach.models import QueueItem


@pytest.fixture
def path(workspace):
    return f"/workspaces/{workspace.key}/steps"


@pytest.fixture
def done(api, path):
    return lambda: [step["key"] for step in api("GET", path)[1] if step["done"]]


def test_steps_tick_themselves(api, path, done, workspace, user, shared):
    steps = api("GET", path)[1]
    assert [s["key"] for s in steps if not s["optional"]] == ["buyers", "agent", "email", "reply"]
    assert done() == []
    api("PATCH", f"/workspaces/{workspace.key}", {"audiences_confirmed": True, "postal_address": "1 Road"})
    item = QueueItem.objects.create(workspace=workspace, person=shared("hirely.com"))
    assert done() == ["buyers", "address"]
    item.status = "sent"
    item.save()
    workspace.reddit_posts.create(reddit_id="a", title="How?", posted_at=timezone.now(), status="replied")
    Connection.objects.create(user=user, client_id="c", name="Claude").workspaces.add(workspace)
    assert done() == ["buyers", "agent", "email", "reply", "address"]
    # What we saw can't be unticked.
    assert api("PUT", f"{path}/email", {"done": False})[1][2]["done"]


def test_a_step_can_be_ticked_by_hand_and_undone(api, path, done):
    for _ in range(2):
        answer = api("PUT", f"{path}/reply", {"done": True})[1]
    assert (answer[3]["done"], answer[3]["seen"]) == (True, False)
    assert done() == ["reply"]
    api("PUT", f"{path}/reply", {"done": False})
    assert done() == []
    assert api("PUT", f"{path}/nothing", {"done": True})[0] == 404


def test_only_the_owner_sees_and_ticks_them(stranger, path):
    assert stranger("GET", path)[0] == 404
    assert stranger("PUT", f"{path}/reply", {"done": True})[0] == 404
