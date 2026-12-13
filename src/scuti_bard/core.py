"""Bard: text to speech on one connector, with a small set of stable options."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass

from .audio import encode_mp3, wav_seconds
from .connectors import DEFAULT_VOICE, ParadeeConnector, SpeechConnector
from .errors import EngineFailed, VoiceUnavailable
from .text import prepare as _prepare_text

# The Paradee model speaks at most 5000 characters, so the text limit cannot grow past it.
MAX_CHARS_LIMIT = 5000


@dataclass(frozen=True)
class Speech:
    audio: bytes
    format: str
    voice: str
    duration_s: float


class Bard:
    """Speak with a :class:`SpeechConnector`; the built-in Paradee model by default."""

    def __init__(
        self,
        connector: SpeechConnector | None = None,
        *,
        models_dir: str | os.PathLike = "models",
        max_chars: int = 5000,
        ffmpeg: str = "ffmpeg",
        max_concurrent: int = 1,
    ) -> None:
        self._connector = connector if connector is not None else ParadeeConnector(models_dir)
        self._max_chars = min(max_chars, MAX_CHARS_LIMIT)
        self._ffmpeg = ffmpeg
        self._slots = asyncio.Semaphore(max_concurrent)

    async def voices(self) -> list[str]:
        """The voices this Bard can speak with right now."""
        return await self._connector.voices()

    async def default_voice(self) -> str:
        """DEFAULT_VOICE when it is offered, otherwise the first voice."""
        offered = await self.voices()
        if not offered:
            raise VoiceUnavailable("No speech voice is available.")
        return DEFAULT_VOICE if DEFAULT_VOICE in offered else offered[0]

    def prepare(self, text: str) -> str:
        """Clean *text* into plain speakable prose; TextRejected when nothing is left."""
        return _prepare_text(text, self._max_chars)

    async def speak(
        self,
        text: str,
        voice: str | None = None,
        *,
        format: str = "wav",
    ) -> Speech:
        """Speak *text* with *voice* (the default voice when None); WAV or MP3 audio."""
        if format not in ("wav", "mp3"):
            raise ValueError("format must be 'wav' or 'mp3'.")
        cleaned = self.prepare(text)
        if voice is None:
            voice = await self.default_voice()
        if voice not in await self.voices():
            raise VoiceUnavailable(f"Voice '{voice}' is not available.")
        async with self._slots:
            try:
                wav = await self._connector.synthesize(cleaned, voice)
            except (ValueError, RuntimeError) as error:
                raise EngineFailed("The speech model could not speak that text.") from error
        seconds = wav_seconds(wav)
        audio = await encode_mp3(wav, self._ffmpeg) if format == "mp3" else wav
        return Speech(audio=audio, format=format, voice=voice, duration_s=seconds)

    async def identity(self) -> str | None:
        """Who is speaking: the connector and model, or None when it cannot be told."""
        return await self._connector.identity()

    async def ready(self) -> bool:
        """Whether this Bard can speak right now. Never raises."""
        return await self._connector.ready()

    async def download(self) -> None:
        """Pull the built-in model weights; EngineFailed when there is nothing to pull."""
        pull = getattr(self._connector, "download", None)
        if pull is None:
            raise EngineFailed("This connection has nothing to download.")
        await pull()
