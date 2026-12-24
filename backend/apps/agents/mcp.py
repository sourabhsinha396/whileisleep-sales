"""The connector: one address that Claude, ChatGPT and any other MCP client can use.

Each request stands alone and gets one JSON answer. Clients on the 2026-07-28 protocol say who they are in every
request; older ones shake hands with `initialize` first.
"""

import json
import logging
from urllib.parse import urlsplit

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from ninja.errors import HttpError
from pydantic import ValidationError

from .models import Connection
from .oauth import LOOPBACK, SCOPE, connection_for, limited
from .tools import INSTRUCTIONS, TOOLS, Tool

log = logging.getLogger(__name__)

MODERN = "2026-07-28"
OLDER = ["2025-11-25", "2025-06-18", "2025-03-26"]
VERSIONS = [MODERN, *OLDER]
INFO = {"name": "whileisleep-sales", "title": "whileisleep sales", "version": "1.0.0"}
CAPABILITIES = {"tools": {"listChanged": False}}
META = "io.modelcontextprotocol"
MAX_BODY = 1_000_000
CALLS_A_MINUTE = 120
# Pages that may call us from a browser. Servers and programs send no Origin.
ORIGINS = {"https://claude.ai", "https://claude.com", "https://chatgpt.com"}


class RpcError(Exception):
    def __init__(self, code: int, message: str, status: int = 400, data: dict | None = None):
        super().__init__(message)
        self.code, self.message, self.status, self.data = code, message, status, data


def reply(request_id, *, status: int = 200, **content) -> JsonResponse:
    return JsonResponse({"jsonrpc": "2.0", "id": request_id, **content}, status=status)


def failed(request_id, error: RpcError) -> JsonResponse:
    body = {"code": error.code, "message": error.message}
    if error.data:
        body["data"] = error.data
    return reply(request_id, status=error.status, error=body)


def knows_origin(request: HttpRequest) -> bool:
    origin = request.headers.get("Origin")
    if not origin or origin == settings.SITE_URL or origin in ORIGINS:
        return True
    try:
        return urlsplit(origin).hostname in LOOPBACK
    except ValueError:
        return False


def sign_in_first(request: HttpRequest) -> HttpResponse:
    where = f"{settings.SITE_URL}/.well-known/oauth-protected-resource/mcp"
    challenge = f'Bearer resource_metadata="{where}", scope="{SCOPE}"'
    if request.headers.get("Authorization"):
        challenge += ', error="invalid_token", error_description="Connect again."'
    response = JsonResponse({"error": "unauthorized"}, status=401)
    response["WWW-Authenticate"] = challenge
    return response


@csrf_exempt
def endpoint(request: HttpRequest) -> HttpResponse:
    if not knows_origin(request):
        return JsonResponse({"error": "forbidden_origin"}, status=403)
    connection = connection_for(request)
    if connection is None:
        return sign_in_first(request)
    if request.method != "POST":
        return HttpResponse(status=405, headers={"Allow": "POST"})
    if int(request.headers.get("Content-Length") or 0) > MAX_BODY:
        return failed(None, RpcError(-32600, "That's too much at once.", 413))
    if limited(f"mcp:{connection.id}:{timezone.now():%H%M}", CALLS_A_MINUTE, 90):
        return failed(None, RpcError(-32000, "Too many calls. Wait a minute.", 429))
    try:
        message = json.loads(request.body)
    except ValueError:
        return failed(None, RpcError(-32700, "That isn't JSON."))
    if not isinstance(message, dict) or not isinstance(message.get("method"), str):
        return failed(None, RpcError(-32600, "Send one JSON-RPC request."))
    if "id" not in message:
        return HttpResponse(status=202)
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    try:
        modern = check_version(request, message["method"], params)
        result = answer(connection, message["method"], params)
    except RpcError as error:
        return failed(message["id"], error)
    Connection.objects.filter(pk=connection.pk).update(last_used_at=timezone.now())
    if modern:
        result = {"resultType": "complete", **result, "_meta": {f"{META}/serverInfo": INFO}}
    return reply(message["id"], result=result)


def check_version(request: HttpRequest, method: str, params: dict) -> bool:
    """Whether the request uses the current protocol."""
    meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
    said, header = meta.get(f"{META}/protocolVersion"), request.headers.get("MCP-Protocol-Version")
    if method == "initialize":
        return False
    asked = said or header
    if asked and asked not in VERSIONS:
        raise RpcError(-32022, "Unsupported protocol version", data={"supported": VERSIONS, "requested": asked})
    if asked != MODERN:
        return False
    if said is None or f"{META}/clientCapabilities" not in meta:
        raise RpcError(-32602, "The request is missing its protocol version or capabilities in _meta.")
    names = {"MCP-Protocol-Version": said, "Mcp-Method": method}
    if method == "tools/call":
        names["Mcp-Name"] = params.get("name")
    for name, value in names.items():
        if request.headers.get(name) != value:
            raise RpcError(-32020, f"The {name} header doesn't match the request.")
    return True


def answer(connection: Connection, method: str, params: dict) -> dict:
    if method == "initialize":
        asked = params.get("protocolVersion")
        return {
            "protocolVersion": asked if asked in OLDER else OLDER[0],
            "capabilities": CAPABILITIES,
            "serverInfo": INFO,
            "instructions": INSTRUCTIONS,
        }
    if method == "server/discover":
        return {
            "supportedVersions": VERSIONS,
            "capabilities": CAPABILITIES,
            "instructions": INSTRUCTIONS,
            "ttlMs": 3_600_000,
            "cacheScope": "public",
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [describe(tool) for tool in TOOLS.values()], "ttlMs": 3_600_000, "cacheScope": "public"}
    if method == "tools/call":
        return call(connection, params)
    raise RpcError(-32601, f"There's no method {method}.", 404)


def describe(tool: Tool) -> dict:
    schema = tool.schema.model_json_schema()
    schema.pop("description", None)
    schema.setdefault("properties", {})
    return {
        "name": tool.name,
        "title": tool.title,
        "description": tool.description,
        "inputSchema": {**schema, "additionalProperties": False},
        "annotations": {
            "title": tool.title,
            "readOnlyHint": tool.reads,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "securitySchemes": [{"type": "oauth2", "scopes": [SCOPE]}],
    }


def call(connection: Connection, params: dict) -> dict:
    tool = TOOLS.get(params.get("name"))
    if tool is None:
        raise RpcError(-32602, "There's no tool with that name.")
    try:
        result = tool.run(connection, tool.schema.model_validate(params.get("arguments") or {}))
        text, wrong = json.dumps(result, ensure_ascii=False, default=str), False
    except ValidationError as problem:
        # Said to the model rather than as a protocol error, so that it can fix its call.
        rows = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in problem.errors()[:8]]
        text, wrong = "\n".join(rows), True
    except HttpError as problem:
        text, wrong = str(problem), True
    except Http404:
        text, wrong = "That isn't there.", True
    except Exception:
        log.exception("Tool %s failed", tool.name)
        text, wrong = "Something went wrong on our side. Try again.", True
    return {"content": [{"type": "text", "text": text}], "isError": wrong}
