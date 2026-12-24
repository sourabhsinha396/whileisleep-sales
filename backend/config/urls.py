from django.contrib import admin
from django.urls import path

from apps.agents import guide, mcp, oauth

from .api import api

RESOURCE, SERVER = ".well-known/oauth-protected-resource", ".well-known/oauth-authorization-server"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    path("mcp", mcp.endpoint),
    path("llms.txt", guide.llms),
    path("skill.md", guide.skill),
    path("oauth/register", oauth.register),
    path("oauth/token", oauth.token),
    path(RESOURCE, oauth.resource_metadata),
    path(f"{RESOURCE}/mcp", oauth.resource_metadata),
    path(SERVER, oauth.server_metadata),
    path(f"{SERVER}/mcp", oauth.server_metadata),
]
