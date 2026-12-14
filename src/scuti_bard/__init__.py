"""scuti_bard: text to speech, as a library and, in another task, the service on top of it."""

from .audio import encode_mp3, wav_seconds
from .connectors import (
    DEFAULT_VOICE,
    HttpConnector,
    OpenAIConnector,
    ParadeeConnector,
    SpeechConnector,
    VOICES,
    download,
)
from .core import Bard, Speech
from .errors import BardError, EngineFailed, TextRejected, VoiceUnavailable
from .text import prepare

__all__ = [
    "Bard",
    "Speech",
    "SpeechConnector",
    "ParadeeConnector",
    "HttpConnector",
    "OpenAIConnector",
    "VOICES",
    "DEFAULT_VOICE",
    "download",
    "prepare",
    "encode_mp3",
    "BardError",
    "TextRejected",
    "VoiceUnavailable",
    "EngineFailed",
]
