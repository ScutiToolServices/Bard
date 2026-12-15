"""Require a caller token on /mcp and /api, and completed setup when given an admin store."""

from __future__ import annotations

import asyncio
import json
import secrets

from .admin_auth import AdminAuth
from .tokens import TokenStore


def _route_path(scope) -> str:
    path, root = scope.get("path", ""), scope.get("root_path", "")
    if root and (path == root or path.startswith(root + "/")):
        return path[len(root):]
    return path

TOKEN_HEADER = b"x-internal-token"


def _protected(path: str) -> bool:
    return path in {"/mcp", "/api"} or path.startswith(("/mcp/", "/api/"))


class TokenMiddleware:
    def __init__(self, app, tokens: TokenStore | None, auth: AdminAuth | None = None, internal_token: str | None = None) -> None:
        if internal_token and auth is None:
            raise ValueError("An internal token requires an admin setup store.")
        if auth is not None and tokens is None:
            raise ValueError("Admin setup requires a caller token store.")
        self.app = app
        self._tokens = tokens
        self._auth = auth
        self._internal_token = internal_token.encode("utf-8") if internal_token else None

    async def __call__(self, scope, receive, send):
        if self._tokens and scope["type"] in {"http", "websocket"} and _protected(_route_path(scope)):
            headers = dict(scope.get("headers") or [])
            if self._auth and await asyncio.to_thread(self._auth.needs_setup):
                status, error, extra = 403, "Admin setup is required", []
            else:
                provided = headers.get(TOKEN_HEADER)
                if self._internal_token and provided and secrets.compare_digest(provided, self._internal_token):
                    status = None
                else:
                    provided_token = provided.decode("latin-1") if provided else ""
                    row = await asyncio.to_thread(self._tokens.lookup, provided_token) if provided_token else None
                    wait = self._tokens.throttle(row) if row else None
                    if row is None:
                        status, error, extra = 401, "Invalid or missing token", []
                    elif wait:
                        status, error, extra = 429, "Too many requests for this token", [(b"retry-after", str(wait).encode())]
                    else:
                        status = None
            if status is not None:
                response_type = "http.response"
                if scope["type"] == "websocket":
                    if not (self._internal_token and status == 403
                            and "websocket.http.response" in scope.get("extensions", {})):
                        await send({"type": "websocket.close", "code": 1008})
                        return
                    response_type = "websocket.http.response"
                body = json.dumps({"error": error}).encode("utf-8")
                await send({"type": f"{response_type}.start", "status": status,
                            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()), *extra]})
                await send({"type": f"{response_type}.body", "body": body})
                return
        await self.app(scope, receive, send)
