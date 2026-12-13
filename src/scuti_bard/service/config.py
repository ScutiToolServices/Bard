"""Bard settings, read from the environment (and optional local dotenv files)."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, replace
from pathlib import Path


from scuti_bard import DEFAULT_VOICE, VOICES

DEFAULT_VOICES = ",".join(VOICES)
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 29400
    data_dir: Path = Path(".data")
    config_dir: Path | None = None  # set when the data folder was moved: the folder that keeps settings.json
    voice: str = DEFAULT_VOICE
    voices: str = DEFAULT_VOICES
    ffmpeg: str = "ffmpeg"
    max_chars: int = 5000
    ttl_seconds: int = 24 * 3600
    quota_bytes: int = 200 * 1024 * 1024
    max_concurrent: int = 1
    # Unlocks /admin/ (settings page). Empty = the page is off and settings stay as the environment set them.
    admin_password: str = ""

    @property
    def state_dir(self) -> Path:
        """Where settings.json and backends.json live: the first data folder, even after the data folder was moved."""
        return self.config_dir or self.data_dir

    @property
    def audio_dir(self) -> Path:
        return self.data_dir / "audio"

    @property
    def exposed_without_auth(self) -> bool:
        """Listening beyond loopback with no admin password means no tokens, so anything that can reach the port could call every tool."""
        return not self.admin_password.strip() and self.host not in LOOPBACK_HOSTS


def _from_environment() -> Settings:
    env = os.environ.get
    voice = env("SERVICE_VOICE") or DEFAULT_VOICE
    return Settings(
        host=env("SERVICE_HOST", "127.0.0.1"),
        port=int(env("SERVICE_PORT", "29400")),
        data_dir=Path(env("SERVICE_DATA_DIR") or ".data"),
        voice=voice,
        voices=env("SERVICE_VOICES", DEFAULT_VOICES),
        ffmpeg=env("SERVICE_FFMPEG", "ffmpeg"),
        max_chars=max(1, min(5000, int(env("SERVICE_MAX_CHARS", "5000")))),
        ttl_seconds=int(env("SERVICE_TTL_HOURS", "24")) * 3600,
        quota_bytes=int(env("SERVICE_QUOTA_MB", "200")) * 1024 * 1024,
        max_concurrent=int(env("SERVICE_MAX_CONCURRENT", "1")),
        admin_password=env("SERVICE_ADMIN_PASSWORD", ""),
    )


def with_saved_data_path(settings: Settings) -> Settings:
    """The admin page's "Data folder" setting moves stored data (audio, uploads, voices, results) to another folder.
    It is read once, here at start. Settings and saved model connections stay in the first folder, which is where this
    value is saved. A folder that cannot be written is ignored."""
    try:
        saved = json.loads((settings.data_dir / "settings.json").read_text("utf-8")).get("data_path")
    except (OSError, ValueError, AttributeError):
        return settings
    if not isinstance(saved, str) or not saved.strip():
        return settings
    target = Path(saved.strip()).expanduser()
    if not target.is_absolute():
        target = Path.cwd() / target
    try:
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".write-test"
        probe.write_text("x")
        probe.unlink()
    except OSError:
        logging.getLogger(__name__).warning("The saved data folder cannot be written; using the default.")
        return settings
    return replace(settings, data_dir=target, config_dir=settings.data_dir)


def load_settings() -> Settings:
    return with_saved_data_path(_from_environment())
