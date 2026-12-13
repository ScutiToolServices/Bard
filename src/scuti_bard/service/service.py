"""Per-request voice selection and owned audio storage around the Bard package."""

from __future__ import annotations

import asyncio
from collections import Counter

from scuti_bard import Bard, BardError, EngineFailed, TextRejected, VoiceUnavailable

from .backend import BardSelection
from .contract import SpeakResult, VoiceList
from .errors import IdentityRequired, QuotaExceeded
from .store import AudioStore


def public_message(error: BardError) -> str:
    if isinstance(error, IdentityRequired):
        return "No signed-in user was sent with this request."
    if isinstance(error, QuotaExceeded):
        return "Your audio storage is full. Wait for older audio to expire and try again."
    if isinstance(error, VoiceUnavailable):
        return "That voice is not available. Call tool_bard_listVoices for the list."
    if isinstance(error, TextRejected):
        return "Send speakable text within the configured character limit."
    if isinstance(error, EngineFailed):
        return "Speech is unavailable. Check the connected server or download the built-in model in admin."
    return "Bard could not complete the request."


async def _default_voice(bard: Bard, offered: list[str], preferred: str) -> str:
    return preferred if preferred in offered else await bard.default_voice()


class BardService:
    def __init__(self, selection: BardSelection, store: AudioStore) -> None:
        self._selection = selection
        self._store = store
        self._locks: dict[tuple[str, str], asyncio.Lock] = {}
        self._users: Counter[tuple[str, str]] = Counter()

    async def list_voices(self) -> tuple[VoiceList, bool]:
        bard, connected, preferred = await self._selection.current()
        try:
            offered = await bard.voices()
        except (EngineFailed, VoiceUnavailable):
            offered = []
        try:
            default = await _default_voice(bard, offered, preferred) if offered else ""
        except (EngineFailed, VoiceUnavailable):
            default = ""
        if default:
            message = f"{len(offered)} voice(s) installed; the default is {default}."
        elif offered:
            message = f"{len(offered)} voice(s) available; no default voice is available."
        else:
            message = "No speech voice is available."
        return VoiceList(voices=offered, default=default, message=message), connected

    async def speak(self, owner: str, text: str, voice: str | None = None) -> SpeakResult:
        if not owner:
            raise IdentityRequired()
        bard, _, preferred = await self._selection.current()
        clean = bard.prepare(text)
        offered = await bard.voices()
        voice = voice or await _default_voice(bard, offered, preferred)
        if voice not in offered:
            raise VoiceUnavailable()
        identity = await bard.identity()
        file_id = AudioStore.file_id(identity, voice, clean)
        key = (owner, file_id)
        lock = self._locks.setdefault(key, asyncio.Lock())
        self._users[key] += 1
        try:
            async with lock:
                stored = await asyncio.to_thread(self._store.get, owner, file_id) if identity is not None else None
                cached = stored is not None
                if stored is None:
                    # Pass original text: the package prepares it internally for synthesis.
                    speech = await bard.speak(text, voice, format="mp3")
                    stored = await asyncio.to_thread(self._store.put, owner, file_id, speech.audio, speech.voice, speech.duration_s)
        except OSError:
            raise BardError() from None
        finally:
            self._users[key] -= 1
            if not self._users[key]:
                del self._users[key], self._locks[key]
        note = ", from cache" if cached else ""
        return SpeakResult(
            file_id=file_id, voice=stored.voice, duration_s=stored.duration_s, size_bytes=stored.size_bytes,
            cached=cached, message=f"Speech ready ({stored.duration_s:.1f} s, voice {stored.voice}{note}). The player is shown in the chat.",
        )
