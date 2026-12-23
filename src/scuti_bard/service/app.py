"""The Bard server: two MCP tools, an audio file route and a health check."""

from __future__ import annotations

import asyncio
import logging
import mimetypes
import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from scuti_bard import Bard, BardError, EngineFailed

from .admin_api import Backends, Slot, Usage, register
from .admin_auth import AdminAuth
from .backend import SPEECH_APIS, SPEECH_SLOT, BardSelection, probe_speech
from .config import Settings
from .contract import SpeakResult, VoiceList
from .errors import IdentityRequired, QuotaExceeded
from .identity import owner_from_context
from .middleware import TokenMiddleware
from .tokens import TokenStore
from .internal_token import load_internal_token
from .options import live, make_config
from .runtime import Config
from .service import BardService, public_message
from .store import AudioStore

INSTRUCTIONS = (
    "Text to speech. Call tool_bard_speak with the text to say; the chat shows a player and a download link. "
    "Pass only text a user should hear. Call tool_bard_listVoices to see the installed voices."
)


WEB_DIR = Path(__file__).with_name("web")
# Windows can register .js as plain text; browsers refuse to run such a module.
mimetypes.add_type("text/javascript", ".js")


class AdminPage(StaticFiles):
    """The built page. Its HTML names files that change with each build, so a browser must ask for it again."""

    def file_response(self, full_path, *args, **kwargs) -> Response:
        response = super().file_response(full_path, *args, **kwargs)
        if str(full_path).endswith(".html"):
            response.headers["Cache-Control"] = "no-cache"
        return response


# Public client requests retain the ordinary internal-token and owner checks.
PLAYGROUND = {"operations": [{
    "label": "Speak", "route": "/api/speak", "method": "POST", "encoding": "json", "response": "json",
    "fields": [
        {"key": "X-Requester-Username", "label": "Requester username", "type": "text", "location": "header",
         "required": True, "default": "playground"},
        {"key": "text", "label": "Text", "type": "textarea", "required": True, "default": "Hello from Bard."},
        {"key": "voice", "label": "Voice", "type": "select", "options": []},
    ],
    "lookup": {"route": "/api/voices", "key": "voices", "field": "voice"},
    "followup": {"route": "/api/files/{file_id}", "method": "GET", "response": "audio"},
}]}


class SpeakIn(BaseModel):
    """Strict HTTP input; the service cleans and bounds spoken text."""
    model_config = ConfigDict(strict=True, extra="forbid")
    text: str
    voice: str | None = None


CONNECT = {
    "host": "bard",
    "port": 29400,
    "paths": [
        {
            "label": "MCP, for Armory",
            "method": "POST",
            "path": "/mcp"
        },
        {
            "label": "Speak",
            "method": "POST",
            "path": "/api/speak"
        },
        {
            "label": "Voices",
            "method": "GET",
            "path": "/api/voices"
        },
        {
            "label": "Audio file",
            "method": "GET",
            "path": "/api/files/{file_id}"
        },
        {
            "label": "Health, no token",
            "method": "GET",
            "path": "/health"
        }
    ]
}


def build_app(
    settings: Settings,
    bard_factory: Callable[[], Bard] | None = None,
    config: Config | None = None,
) -> Starlette:
    """Build the service. A zero-argument factory can supply a Bard for this app instance."""
    if config is None:
        config = make_config(settings)
    base, settings = settings, live(settings, config)
    backends = Backends(base.state_dir / "backends.json")
    tokens = TokenStore(base.state_dir / "tokens.json", "bard_")
    auth = AdminAuth(base.state_dir)
    usage = Usage()
    selection = BardSelection(settings, backends, bard_factory)
    store = AudioStore(base.audio_dir, lambda: settings.ttl_seconds, lambda: settings.quota_bytes)
    service = BardService(selection, store)
    internal_token = load_internal_token()
    mcp = FastMCP(name="bard", instructions=INSTRUCTIONS, host=settings.host, port=settings.port)

    @mcp.tool(meta={"keywords": ["speak", "say", "read aloud", "tts", "voice", "audio"], "display_label": "Generating speech"})
    async def tool_bard_speak(
        text: Annotated[str, Field(description="The text to speak. Markdown is stripped; code blocks are skipped.")],
        voice: Annotated[str | None, Field(description="An installed voice name. Omit it for the default voice.")] = None,
        ctx: Context = None,
    ) -> SpeakResult:
        """Turn text into spoken English (MP3). Creates an audio file owned by the asking user; the chat shows
        a player and a download link, so do not paste a link yourself. Returns the file id, duration and a summary."""
        try:
            owner = owner_from_context(ctx)
            async with usage.track(owner, "speak"):
                return await service.speak(owner, text, voice)
        except BardError as error:
            raise ToolError(public_message(error)) from None

    @mcp.tool(
        meta={"keywords": ["voices", "tts"], "display_label": "Listing voices"},
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )
    async def tool_bard_listVoices() -> VoiceList:
        """List the installed voices and the default one. Read-only."""
        result, _ = await service.list_voices()
        return result

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> Response:
        try:
            async with asyncio.timeout(4.5):
                bard, _, _ = await selection.current()
                ready = bool(await bard.ready())
        except (BardError, OSError, TimeoutError):
            ready = False
        return JSONResponse({"ok": True, "ready": ready})

    @mcp.custom_route("/api/files/{file_id}", methods=["GET"])
    async def audio(request: Request) -> Response:
        owner = request.headers.get("x-requester-username", "").strip()
        if not owner:
            return JSONResponse({"error": "identity_required"}, status_code=401)
        file_id = request.path_params["file_id"]
        stored = await asyncio.to_thread(store.get, owner, file_id)
        if stored is None:
            return JSONResponse({"error": "file_not_found"}, status_code=404)
        return FileResponse(
            stored.path,
            media_type="audio/mpeg",
            headers={
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Disposition": f'inline; filename="bard-{file_id[:8]}.mp3"',
            },
        )

    @mcp.custom_route("/api/speak", methods=["POST"])
    async def speak(request: Request) -> Response:
        """Generate owned audio using the existing text preparation and cache."""
        owner = request.headers.get("x-requester-username", "").strip()
        if not owner:
            return JSONResponse({"error": "identity_required"}, status_code=401)
        try:
            body = SpeakIn.model_validate(await request.json())
        except (ValueError, ValidationError):
            return JSONResponse({"error": "invalid_request", "message": "Send text and an optional installed voice."}, status_code=400)
        try:
            async with usage.track(owner, "speak"):
                result = await service.speak(owner, body.text, body.voice)
        except BardError as error:
            code = 401 if isinstance(error, IdentityRequired) else 413 if isinstance(error, QuotaExceeded) else 503 if isinstance(error, EngineFailed) else 400
            return JSONResponse({"error": error.code, "message": public_message(error)}, status_code=code)
        return JSONResponse({"file_id": result.file_id, "duration_s": result.duration_s, "voice": result.voice})

    @mcp.custom_route("/api/voices", methods=["GET"])
    async def voices(request: Request) -> Response:
        """Only installed voices; clients choose a voice explicitly on each run."""
        if not request.headers.get("x-requester-username", "").strip():
            return JSONResponse({"error": "identity_required"}, status_code=401)
        result, connected = await service.list_voices()
        models = {"piper": [], "paradee": [] if connected else result.voices,
                  "connected": result.voices if connected else []}
        return JSONResponse({"voices": result.voices, "models": models})

    async def status() -> list[dict[str, str]]:
        (result, connected), downloaded = await asyncio.gather(service.list_voices(), selection.downloaded())
        return [
            {"label": "Default voice", "value": result.default or "Unavailable"},
            {"label": "Voices", "value": f"{len(result.voices)} available"},
            {"label": "Speech", "value": "Connected server" if connected else "Built-in Paradee"},
            {"label": "Built-in model", "value": "Downloaded" if downloaded else "Not downloaded"},
        ]

    denied = register(mcp, connect=CONNECT, service="Bard", auth=auth, usage=usage,
                      backends=backends, tokens=tokens, status=status, playground=PLAYGROUND, slots=[
        Slot(SPEECH_SLOT, "Speech", "Leave the address empty to use built-in Paradee. Or connect LocalRouter (or compatible) or OpenAI.",
             probe_speech, "http://127.0.0.1:29656", local=True, apis=SPEECH_APIS),
    ])

    download_task: asyncio.Task[JSONResponse] | None = None

    async def download_builtin() -> JSONResponse:
        try:
            bard = await selection.builtin()
            await bard.download()
        except Exception:
            # Model libraries may raise errors containing local paths or upstream details.
            return JSONResponse({"ok": False, "message": "Could not download the built-in model. Check that built-in support is installed and try again."}, status_code=503)
        return JSONResponse({"ok": True, "message": "Built-in model downloaded."})

    @mcp.custom_route("/admin/download", methods=["POST"])
    async def admin_download(request: Request) -> Response:
        nonlocal download_task
        if (refused := await denied(request)) is not None:
            return refused
        if download_task is not None and not download_task.done():
            return JSONResponse({"ok": False, "message": "A download is already running."}, status_code=409)
        download_task = asyncio.create_task(download_builtin())
        return await asyncio.shield(download_task)

    @mcp.custom_route("/admin/settings", methods=["GET", "PUT"])
    async def admin_settings(request: Request) -> Response:
        if (refused := await denied(request)) is not None:
            return refused
        if request.method == "PUT":
            try:
                values = (await request.json())["values"]
                if not isinstance(values, dict):
                    raise TypeError
            except (ValueError, KeyError, TypeError):
                return JSONResponse({"detail": "Send {\"values\": {...}}."}, status_code=422)
            try:
                await asyncio.to_thread(config.set, values)
            except ValueError as error:
                return JSONResponse({"detail": str(error)}, status_code=422)
        return JSONResponse({"service": "Bard", "settings": await asyncio.to_thread(config.describe)})

    app = mcp.streamable_http_app()
    session_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: Starlette):
        await auth.log_setup_code(logging.getLogger(__name__))
        await selection.initialize()
        await asyncio.to_thread(store.sweep)
        async with session_lifespan(application) as state:
            yield state

    app.router.lifespan_context = lifespan
    web_dir = Path(os.environ.get("SERVICE_WEB_DIR") or WEB_DIR)
    app.router.routes.append(Mount("/admin", AdminPage(directory=web_dir, html=True, check_dir=False)))
    app.add_middleware(TokenMiddleware, tokens=tokens, auth=auth, internal_token=internal_token)
    return app
