from django.conf import settings
from django.db import transaction
from ninja.errors import HttpError

from apps.accounts.models import User
from config.web import domain_of

from .models import Workspace


def create_workspace(owner: User, website: str, name: str = "") -> Workspace:
    """Starts reading the website, if there is one."""
    from apps.outreach.tasks import set_up_workspace

    domain = domain_of(website) if website.strip() else ""
    if website.strip() and not domain:
        raise HttpError(400, "That doesn't look like a website. Try something like yoursite.com.")
    if owner.workspaces.count() >= settings.MAX_WORKSPACES:
        raise HttpError(400, f"You can have up to {settings.MAX_WORKSPACES} workspaces.")
    workspace = Workspace.objects.create(
        owner=owner,
        name=name.strip() or domain or "My product",
        website=domain,
        sender_name=owner.name,
        reading=Workspace.Reading.READING if domain else Workspace.Reading.ASK,
    )
    if domain:
        transaction.on_commit(lambda: set_up_workspace.delay(workspace.id))
    return workspace
