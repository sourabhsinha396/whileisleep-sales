import pytest
from django.apps import apps
from django.contrib import admin
from django.core.checks import run_checks
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.outreach.models import DoNotContact, Outcome, QueueItem
from apps.sending.models import Mailbox
from apps.workspaces.models import Workspace


@pytest.fixture
def staff(db):
    client = Client()
    client.force_login(User.objects.create_superuser("boss@sales.test", "long-enough-pass"))
    return client


def page(model, name, *args):
    return reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_{name}", args=args)


def save(client, row, **changes):
    """Opens a row and saves it as a browser would, with some fields changed."""
    data = {}
    url = page(type(row), "change", row.pk)
    form = client.get(url).context["adminform"].form
    for field in form:
        value, widget = field.value(), field.field.widget
        if hasattr(widget, "decompress"):
            data |= {f"{field.html_name}_{n}": part or "" for n, part in enumerate(widget.decompress(value))}
        elif value not in (None, False) and getattr(widget, "input_type", "") != "password":
            data[field.html_name] = value
    response = client.post(url, data | changes)
    assert response.status_code == 302, response.context["errors"]
    row.refresh_from_db()


@pytest.mark.parametrize("model", apps.get_models(), ids=lambda model: model._meta.label)
def test_every_table_is_there_and_can_be_edited(staff, rf, model):
    assert staff.get(page(model, "changelist"), {"q": "x"}).status_code == 200
    assert staff.get(page(model, "add")).status_code == 200
    request = rf.get("/")
    request.user = User.objects.get()
    table = admin.site.get_model_admin(model)
    assert all(table.get_model_perms(request).values())
    assert table.search_fields and not table.list_filter


def test_checks_pass():
    assert run_checks() == []


def test_a_row_with_empty_lists_can_be_saved(staff, workspace):
    save(staff, workspace, name="Renamed")
    assert workspace.name == "Renamed" and workspace.keywords == []
    save(staff, workspace, keywords='["hiring"]')
    assert workspace.keywords == ["hiring"]


def test_a_secret_is_never_shown_and_stays_unless_replaced(staff, workspace):
    box = Mailbox.objects.create(workspace=workspace, email="me@shop.com", refresh_token="very-secret")
    assert b"very-secret" not in staff.get(page(Mailbox, "change", box.pk)).content
    save(staff, box, daily_limit=5)
    assert (box.daily_limit, box.refresh_token) == (5, "very-secret")
    save(staff, box, refresh_token="another")
    assert box.refresh_token == "another"


def test_accounts_can_be_added_and_changed(staff):
    password = {"usable_password": "true", "password1": "long-enough-pass", "password2": "long-enough-pass"}
    assert staff.post(page(User, "add"), {"email": "New@Shop.com", **password}).status_code == 302
    user = User.objects.get(email="new@shop.com")
    assert user.check_password("long-enough-pass")
    save(staff, user, paid="on", plan="pro")
    assert user.is_pro and user.check_password("long-enough-pass")


def test_adding_with_a_date_the_database_sets(staff, workspace):
    assert b"DatabaseDefault" not in staff.get(page(DoNotContact, "add")).content
    data = {"workspace": workspace.pk, "value": "a.com", "created_at_0": "2026-12-01", "created_at_1": "10:00"}
    assert staff.post(page(DoNotContact, "add"), data).status_code == 302


def test_the_first_row_looks_in_each_column(staff, workspace, user):
    other = Workspace.objects.create(owner=User.objects.get(email="boss@sales.test"), name="Other", reading="ask")

    def found(**columns):
        response = staff.get(page(Workspace, "changelist"), {f"c-{k}": v for k, v in columns.items()})
        assert response.status_code == 200 and b'class="columns"' in response.content
        return list(response.context["cl"].queryset)

    assert found() == [workspace, other]
    assert found(name="tests") == [workspace]
    assert found(reading="ask") == [other]
    assert found(owner=user.pk) == [workspace]
    assert found(created_at=timezone.now().date()) == [workspace, other]
    assert found(name="tests", reading="ask") == []
    assert found(audiences_confirmed="False") == [workspace, other]
    # Nonsense in the address is ignored.
    assert found(owner="abc", created_at="x") == [workspace, other]


def test_the_first_row_and_the_search_keep_each_other(staff, workspace):
    text = staff.get(page(Workspace, "changelist"), {"q": "Tests", "c-reading": "done", "o": "1"}).content.decode()
    columns = text.split('<form id="columns"')[1].split("</form>")[0]
    assert 'name="q" value="Tests"' in columns and 'name="o"' in columns
    assert 'name="c-reading" value="done"' in text.split('id="changelist-search"')[1].split("</form>")[0]


def test_autocomplete_finds_linked_rows(staff, workspace, shared):
    item = QueueItem.objects.create(workspace=workspace, person=shared("acme.com", name="Anna"))
    ask = {"app_label": "outreach", "model_name": "outcome", "field_name": "item", "term": "anna"}
    assert staff.get(reverse("admin:autocomplete"), ask).json()["results"][0]["id"] == str(item.pk)
    assert b"admin-autocomplete" in staff.get(page(Outcome, "add")).content
