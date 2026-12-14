"""Resolve the saved speech slot without owning any synthesis logic."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from pathlib import Path

from scuti_bard import Bard, BardError, HttpConnector, OpenAIConnector, ParadeeConnector
from scuti_bard.connectors import OPENAI_VOICES, VOICES

from .admin_api import Backends, ProbeError
from .config import Settings

SPEECH_SLOT = "speech"
SPEECH_APIS = ("localrouter", "openai")


async def probe_speech(url: str, token: str) -> str:
    # HttpConnector.model uses GET /v1/models with Bearer auth and selects the speech slot.
    try:
        async with asyncio.timeout(5):
            model = await HttpConnector(url, token=token).model()
    except (BardError, TimeoutError):
        raise ProbeError("Could not identify the speech model. Check the address and token.") from None
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", model) or (token and token in model):
        return "A speech model is active, but its identifier cannot be displayed."
    return f"Active speech model: {model}"


class BardSelection:
    def __init__(self, settings: Settings, backends: Backends, bard_factory: Callable[[], Bard] | None) -> None:
        self._settings = settings
        self._backends = backends
        self._models_dir: Path = settings.state_dir / "models"
        self._local = None if bard_factory else ParadeeConnector(self._models_dir)
        self._injected = bard_factory() if bard_factory else None
        self._max_concurrent: int | None = None
        self._http_key: tuple[str, str, tuple[str, ...], str, str] | None = None
        self._http: HttpConnector | None = None
        self._local_bard: tuple[tuple[int, str], Bard] | None = None
        self._remote_bard: tuple[tuple[int, str], Bard] | None = None

    async def initialize(self) -> None:
        # Concurrency is restart-only, unlike max_chars and ffmpeg.
        if self._max_concurrent is None:
            self._max_concurrent = await asyncio.to_thread(lambda: self._settings.max_concurrent)

    def _new_bard(self, connector: ParadeeConnector | HttpConnector | None, options: tuple[int, str]) -> Bard:
        return Bard(connector, models_dir=self._models_dir, max_chars=options[0], ffmpeg=options[1],
                    max_concurrent=self._max_concurrent or 1)

    def _builtin(self, options: tuple[int, str]) -> Bard:
        if self._injected is not None:
            return self._injected
        if self._local_bard is None or self._local_bard[0] != options:
            self._local_bard = (options, self._new_bard(self._local, options))
        return self._local_bard[1]

    async def builtin(self) -> Bard:
        await self.initialize()
        return self._builtin(await asyncio.to_thread(self._options))

    async def downloaded(self) -> bool:
        if self._injected is not None:
            return await self._injected.ready()
        # Report the installed files even when the optional built-in dependencies are absent.
        folder = self._models_dir
        return await asyncio.to_thread(lambda: (folder / "config.json").is_file()
                                       and (folder / "onnx/paradee_int8.onnx").is_file())

    def _options(self) -> tuple[int, str]:
        return max(1, min(self._settings.max_chars, 5000)), self._settings.ffmpeg

    def _request_settings(self) -> tuple[tuple[int, str], str, tuple[str, ...]]:
        voices = tuple(dict.fromkeys(v.strip() for v in self._settings.voices.split(",") if v.strip()))
        return self._options(), self._settings.voice, voices

    async def current(self) -> tuple[Bard, bool, str]:
        await self.initialize()
        remote = await self._backends.call(self._backends.get, SPEECH_SLOT)
        options, preferred, voices = await asyncio.to_thread(self._request_settings)
        if self._injected is not None:
            return self._injected, remote is not None, preferred
        if remote is None:
            return self._builtin(options), False, preferred
        url, token = remote
        api, model = await self._backends.call(self._backends.provider, SPEECH_SLOT)
        key = (url, token, voices, api, model)
        if key != self._http_key:
            if api == "openai":
                # Paradee's names mean nothing to OpenAI, so only names the admin added count.
                named = [voice for voice in voices if voice not in VOICES]
                self._http = OpenAIConnector(model, token, url, voices=named or OPENAI_VOICES)
            else:
                self._http = HttpConnector(url, token=token, voices=voices)
            self._http_key = key
            self._remote_bard = None
        if self._remote_bard is None or self._remote_bard[0] != options:
            self._remote_bard = (options, self._new_bard(self._http, options))
        return self._remote_bard[1], True, preferred
