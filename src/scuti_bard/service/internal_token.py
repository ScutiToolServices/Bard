"""Read or create the service's shared internal token at startup."""

from __future__ import annotations

import os
import secrets
import stat
import tempfile
from collections.abc import Mapping
from pathlib import Path

INTERNAL_TOKEN_ENV = "SERVICE_INTERNAL_TOKEN_FILE"


def load_internal_token(environ: Mapping[str, str] | None = None) -> str | None:
    """Return the configured token, or None when no file is configured."""
    path_str = (os.environ if environ is None else environ).get(INTERNAL_TOKEN_ENV)
    if not path_str:
        return None
    path = Path(path_str)
    try:
        try:
            if path.is_file() and not path.stat().st_size:
                path.unlink()  # an empty file holds no token; write a new one
            return _read_token(path)
        except FileNotFoundError:
            pass
        path.parent.mkdir(parents=True, exist_ok=True)
        token = secrets.token_hex(32)
        fd, name = tempfile.mkstemp(dir=path.parent, prefix=".internal-token-")
        temporary = Path(name)
        try:
            with os.fdopen(fd, "w", encoding="ascii") as handle:
                if os.name == "posix":
                    os.fchmod(handle.fileno(), 0o600)
                handle.write(token)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                # Publish only if another process has not already published its token.
                os.link(temporary, path)
            except FileExistsError:
                return _read_token(path)
            return token
        finally:
            temporary.unlink(missing_ok=True)
    except (OSError, ValueError):
        raise RuntimeError("Could not load the configured internal token.") from None


def _read_token(path: Path) -> str:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), encoding="ascii") as handle:
        mode = os.fstat(handle.fileno()).st_mode
        if not stat.S_ISREG(mode) or (os.name == "posix" and stat.S_IMODE(mode) != 0o600):
            raise ValueError
        raw = handle.read(4097)
    token = raw.strip()
    if not token or len(raw) > 4096 or not all(" " <= char <= "~" for char in token):
        raise ValueError
    return token
