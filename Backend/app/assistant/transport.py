"""/mcp over Streamable HTTP, behind bearer-token auth.

The MCP SDK serves the protocol (stateless, JSON responses, so it works behind
nginx without sticky sessions). In front of it, this wrapper checks the
`Authorization: Bearer` token (a personal token or an OAuth access token) and
answers 401 with the `WWW-Authenticate` header that tells MCP clients where to
start OAuth.

DNS-rebinding/Origin checks from the SDK are off on purpose: every request
must carry a bearer token in a header, which a web page can't get or attach
on its own, and the public Host differs per deployment.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio
from fastapi import FastAPI
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from app.assistant import tools
from app.assistant.oauth import www_authenticate
from app.assistant.tokens import Principal, authenticate_bearer
from app.assistant.urls import MCP_PATH, public_base_url
from app.config import settings
from app.database import get_db


class MCPEndpoint:
    def __init__(self) -> None:
        self._app: ASGIApp | None = None

    @asynccontextmanager
    async def running(self) -> AsyncIterator[None]:
        # a session manager runs once, so each app start (and each test client) gets a new one
        self._app = tools.mcp.streamable_http_app(
            streamable_http_path=MCP_PATH,
            stateless_http=True,
            json_response=True,
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        )
        async with tools.mcp.session_manager.run():
            yield
        self._app = None

    @staticmethod
    def _authenticate(token: str) -> Principal | None:
        with tools._session() as db:
            return authenticate_bearer(db, token)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope)
        if not settings.MCP_ENABLED or self._app is None:
            await JSONResponse({"detail": "Not Found"}, status_code=404)(scope, receive, send)
            return
        base = public_base_url(request)
        header = request.headers.get("authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            await self._unauthorized(base, None, "Sign in to use Pocketman")(scope, receive, send)
            return
        principal = await anyio.to_thread.run_sync(self._authenticate, token.strip())
        if principal is None:
            await self._unauthorized(base, "invalid_token", "Token is invalid, expired or revoked")(
                scope, receive, send
            )
            return
        scope.setdefault("state", {})[tools.PRINCIPAL_STATE_KEY] = principal
        # the SDK's app routes on the exact path
        scope["path"] = MCP_PATH
        scope["raw_path"] = MCP_PATH.encode()
        await self._app(scope, receive, send)

    @staticmethod
    def _unauthorized(base: str, error: str | None, message: str) -> JSONResponse:
        return JSONResponse(
            {"error": error or "unauthorized", "error_description": message},
            status_code=401,
            headers={"WWW-Authenticate": www_authenticate(base, error)},
        )


endpoint = MCPEndpoint()


def install(app: FastAPI) -> None:
    """Mount /mcp, and let tools open DB sessions through the same dependency
    the routers use (so test overrides of get_db apply to MCP calls too)."""

    def provider():
        yield from app.dependency_overrides.get(get_db, get_db)()

    tools.set_db_provider(provider)
    app.router.routes.append(Route(MCP_PATH, endpoint=endpoint))
    app.router.routes.append(Route(MCP_PATH + "/", endpoint=endpoint))
