from django.http import HttpRequest
from ninja import NinjaAPI
from ninja.security import SessionAuth

from apps.accounts.apis import api as accounts
from apps.agents.apis import api as agents
from apps.billing.apis import api as billing
from apps.outreach.apis import api as outreach
from apps.reddit.apis import api as reddit
from apps.sending.apis import api as sending
from apps.videos.apis import api as videos
from apps.workspaces.apis import api as workspaces
from apps.x.apis import api as x

# Exempt from CSRF tokens on purpose; settings.base explains what protects it instead.
api = NinjaAPI(title="Sales", auth=SessionAuth(csrf=False), docs_url=None, openapi_url=None)
api.add_router("", accounts)
api.add_router("", workspaces)
api.add_router("", outreach)
api.add_router("", sending)
api.add_router("", videos)
api.add_router("", reddit)
api.add_router("", x)
api.add_router("", agents)
api.add_router("", billing)


@api.get("/health", auth=None)
def health(request: HttpRequest):
    return {"ok": True}
