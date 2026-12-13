"""Audio helpers: ffmpeg WAV->MP3 encoding and WAV duration."""

from __future__ import annotations

import asyncio
import io
import wave
from typing import cast

from .errors import EngineFailed


async def encode_mp3(wav: bytes, ffmpeg: str = "ffmpeg") -> bytes:
    """Encode 16-bit mono WAV bytes to MP3 with ffmpeg (asyncio subprocess)."""
    try:
        proc = await asyncio.create_subprocess_exec(
            ffmpeg,
            "-loglevel",
            "error",
            "-f",
            "wav",
            "-i",
            "pipe:0",
            "-codec:a",
            "libmp3lame",
            "-q:a",
            "4",
            "-f",
            "mp3",
            "pipe:1",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as error:
        raise EngineFailed("ffmpeg was not found on the Bard host.") from error
    out, err = await proc.communicate(wav)
    if proc.returncode != 0:
        detail = err.decode("utf-8", "replace").strip()[:200]
        raise EngineFailed(f"ffmpeg could not encode the audio: {detail}")
    return out


def wav_seconds(wav: bytes) -> float:
    """Return the duration in seconds of 16-bit mono WAV bytes (EngineFailed if unreadable)."""
    try:
        with wave.open(io.BytesIO(wav)) as wav_file:
            frames = wav_file.getnframes()
            rate = wav_file.getframerate()
            if rate == 0:
                raise EngineFailed("The audio has no playable length.")
            return cast(float, frames / rate)
    except (wave.Error, EOFError, ZeroDivisionError, OSError) as error:
        raise EngineFailed("The audio could not be read.") from error
