"""Connectors: the built-in Paradee model and an OpenAI-compatible HTTP speech service."""

from __future__ import annotations

import asyncio
import importlib.metadata
import io
import os
import time
import wave
from pathlib import Path
from typing import Protocol, Sequence
from urllib.parse import quote

import httpx

from .errors import BardError, EngineFailed, VoiceUnavailable

VOICES = ("af_heart", "bf_isabella", "am_puck", "bm_fable")
DEFAULT_VOICE = "af_heart"
OPENAI_VOICES = ("alloy", "ash", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer")

_PARADEE_MODEL = "onnx/paradee_int8.onnx"
_PARADEE_CONFIG = "config.json"
_PARADEE_BUILD = "int8"
_PARADEE_DIST = "scuti-tts-paradee"
_MODELS_TTL_S = 30.0


class SpeechConnector(Protocol):
    """A source of 16-bit mono WAV speech."""

    async def voices(self) -> list[str]:
        """The voices this connector can speak with."""
        ...

    async def synthesize(self, text: str, voice: str) -> bytes:
        """Turn *text* into 16-bit mono WAV bytes with *voice*."""
        ...

    async def identity(self) -> str | None:
        """A stable name of the connector and model; None when it cannot be told."""
        ...

    async def ready(self) -> bool:
        """Whether the connector can speak right now. Never raises."""
        ...


def _raise_for_status(status: int, not_found: str) -> None:
    """The one error table of the HTTP connector. Messages never carry the URL, the
    token or the server's text."""
    if status in (401, 403):
        raise EngineFailed("The speech service refused the token.")
    if status == 404:
        raise VoiceUnavailable(not_found)
    if status in (400, 422):
        raise EngineFailed("The text or voice was refused.")
    if not 200 <= status < 300:
        raise EngineFailed("The speech service could not make that audio. Try again.")


async def download(folder: str | os.PathLike) -> Path:
    """Pull the built-in Paradee weights into *folder* (off the event loop)."""
    try:
        import scuti_tts_paradee
    except ImportError as error:
        raise EngineFailed("Install scuti-bard[builtin] to use the built-in model.") from error
    return await scuti_tts_paradee.download(folder)


class ParadeeConnector:
    """The built-in Paradee model: weights in *folder*, loaded once on first use.

    It never downloads by itself; call :meth:`download` first when the weights are
    missing. A failed load may be retried on the next use."""

    def __init__(self, folder: str | os.PathLike) -> None:
        self._folder = Path(folder)
        self._lock = asyncio.Lock()
        self._model: object | None = None

    async def _files_present(self) -> bool:
        def check() -> bool:
            return (
                (self._folder / _PARADEE_MODEL).is_file()
                and (self._folder / _PARADEE_CONFIG).is_file()
            )

        return await asyncio.to_thread(check)

    async def _ensure_loaded(self) -> object:
        if self._model is not None:
            return self._model
        async with self._lock:
            if self._model is not None:
                return self._model
            if not await self._files_present():
                raise EngineFailed(
                    "The built-in model weights are missing. Download the model first."
                )
            try:
                import scuti_tts_paradee
            except ImportError as error:
                raise EngineFailed(
                    "Install scuti-bard[builtin] to use the built-in model."
                ) from error
            try:
                self._model = await scuti_tts_paradee.Paradee.load(self._folder)
            except Exception as error:
                # Keep the failure unremembered so the next use retries the load.
                raise EngineFailed(
                    "The built-in model could not be loaded. Try again."
                ) from error
            return self._model

    async def voices(self) -> list[str]:
        model = await self._ensure_loaded()
        return [str(name) for name in model.voices]

    async def synthesize(self, text: str, voice: str) -> bytes:
        model = await self._ensure_loaded()
        try:
            return await model.synthesize(text, voice=voice)
        except (ValueError, RuntimeError) as error:
            raise EngineFailed("The built-in model could not speak that text.") from error

    async def identity(self) -> str | None:
        def read_version() -> str | None:
            try:
                return importlib.metadata.version(_PARADEE_DIST)
            except Exception:
                return None

        version = await asyncio.to_thread(read_version)
        if version is None:
            return None
        return f"paradee:{version}:{_PARADEE_BUILD}"

    async def ready(self) -> bool:
        try:
            import scuti_tts_paradee  # noqa: F401
        except ImportError:
            return False
        return await self._files_present()

    async def download(self) -> None:
        """Pull the weights this connector reads from; safe while the model is loaded."""
        await download(self._folder)


class HttpConnector:
    """An OpenAI-compatible speech service at *url* (a LocalRouter or the like)."""

    def __init__(
        self,
        url: str,
        token: str = "",
        voices: Sequence[str] = VOICES,
        *,
        timeout_s: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._url = url.rstrip("/")
        self._token = token
        self._voices = list(voices)
        self._timeout_s = timeout_s
        self._client = client
        self._model: str | None = None
        self._model_at = 0.0

    def _headers(self) -> dict[str, str]:
        if not self._token:
            return {}
        return {"Authorization": f"Bearer {self._token}"}

    def _new_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self._timeout_s, follow_redirects=False)

    async def model(self) -> str:
        """The id of the router's speech model, kept for 30 s."""
        if self._model is not None and time.monotonic() - self._model_at < _MODELS_TTL_S:
            return self._model
        own = self._client is None
        http = self._client if self._client is not None else self._new_client()
        try:
            try:
                reply = await http.get(
                    f"{self._url}/v1/models",
                    headers=self._headers(),
                    follow_redirects=False,
                )
            except (httpx.HTTPError, httpx.InvalidURL) as error:
                raise EngineFailed("The speech service could not be reached.") from error
            _raise_for_status(reply.status_code, "The requested voice is not available.")
            try:
                data = reply.json()["data"]
            except (ValueError, KeyError, TypeError) as error:
                raise EngineFailed("The speech model could not be read.") from error
            if not isinstance(data, list):
                raise EngineFailed("The speech model could not be read.")
            model: str | None = None
            for entry in data:
                if isinstance(entry, dict) and entry.get("slot") == "speech":
                    candidate = entry.get("id")
                    model = candidate if isinstance(candidate, str) and candidate else None
                    break
            if model is None:
                raise EngineFailed("The speech model could not be read.")
            self._model = model
            self._model_at = time.monotonic()
            return model
        finally:
            if own:
                await http.aclose()

    async def voices(self) -> list[str]:
        return list(self._voices)

    async def synthesize(self, text: str, voice: str) -> bytes:
        payload = self._payload(text, voice)
        own = self._client is None
        http = self._client if self._client is not None else self._new_client()
        try:
            try:
                reply = await http.post(
                    f"{self._url}/v1/audio/speech",
                    json=payload,
                    headers=self._headers(),
                    follow_redirects=False,
                )
            except (httpx.HTTPError, httpx.InvalidURL) as error:
                raise EngineFailed("The speech service could not be reached.") from error
        finally:
            if own:
                await http.aclose()
        _raise_for_status(reply.status_code, f"Voice '{voice}' is not available.")
        return reply.content

    def _payload(self, text: str, voice: str) -> dict:
        return {"input": text, "voice": voice, "response_format": "wav"}

    async def identity(self) -> str | None:
        try:
            model = await self.model()
        except BardError:
            return None
        return f"http:{self._url}:{model}"

    async def ready(self) -> bool:
        try:
            await self.model()
            return True
        except BardError:
            return False


def _wav(pcm: bytes) -> bytes:
    """OpenAI's "pcm" speech (16-bit mono at 24 kHz) as a WAV file."""
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(24000)
        file.writeframes(pcm)
    return out.getvalue()


class OpenAIConnector(HttpConnector):
    """Speech by OpenAI with the model you name."""

    def __init__(
        self,
        model: str,
        token: str,
        url: str = "",
        voices: Sequence[str] = OPENAI_VOICES,
        *,
        timeout_s: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(url or "https://api.openai.com", token, voices, timeout_s=timeout_s, client=client)
        self._name = model

    async def model(self) -> str:
        """The configured model, checked with OpenAI at most every 30 s."""
        if self._model is not None and time.monotonic() - self._model_at < _MODELS_TTL_S:
            return self._model
        own = self._client is None
        http = self._client if self._client is not None else self._new_client()
        try:
            try:
                reply = await http.get(f"{self._url}/v1/models/{quote(self._name, safe='')}",
                                       headers=self._headers(), follow_redirects=False)
            except (httpx.HTTPError, httpx.InvalidURL) as error:
                raise EngineFailed("The speech service could not be reached.") from error
        finally:
            if own:
                await http.aclose()
        if not 200 <= reply.status_code < 300:
            raise EngineFailed("The speech model could not be read.")
        self._model, self._model_at = self._name, time.monotonic()
        return self._name

    def _payload(self, text: str, voice: str) -> dict:
        # Raw PCM: a streamed WAV header need not carry the real length.
        return {"model": self._name, "input": text, "voice": voice, "response_format": "pcm"}

    async def synthesize(self, text: str, voice: str) -> bytes:
        pcm = await super().synthesize(text, voice)
        if not pcm or len(pcm) % 2:
            raise EngineFailed("The speech service did not return audio.")
        return await asyncio.to_thread(_wav, pcm)
