"""Require a caller token on /mcp and /api, and completed setup when given an admin store."""

from __future__ import annotations

import asyncio
import json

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
    def __init__(self, app, tokens: TokenStore | None, auth: AdminAuth | None = None) -> None:
        if auth is not None and tokens is None:
            raise ValueError("Admin setup requires a caller token store.")
        self.app = app
        self._tokens = tokens
        self._auth = auth

    async def __call__(self, scope, receive, send):
        if self._tokens and scope["type"] in {"http", "websocket"} and _protected(_route_path(scope)):
            if self._auth and await asyncio.to_thread(self._auth.needs_setup):
                status, error, extra = 403, "Admin setup is required", []
            else:
                provided = dict(scope.get("headers") or []).get(TOKEN_HEADER, b"").decode("latin-1")
                row = await asyncio.to_thread(self._tokens.lookup, provided) if provided else None
                wait = self._tokens.throttle(row) if row else None
                if row is None:
                    status, error, extra = 401, "Invalid or missing token", []
                elif wait:
                    status, error, extra = 429, "Too many requests for this token", [(b"retry-after", str(wait).encode())]
                else:
                    status = None
            if status is not None:
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                    return
                body = json.dumps({"error": error}).encode("utf-8")
                await send({"type": "http.response.start", "status": status,
                            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()), *extra]})
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)
