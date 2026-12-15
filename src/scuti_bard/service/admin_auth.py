"""First-run admin credentials. Call database and password operations off the event loop."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import hmac
import logging
import secrets
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

MIN_PASSWORD = 12
MAX_PASSWORD = 200
_SETUP_LENGTH = 32  # token_urlsafe(24)


class AuthError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class AttemptGate:
    """Bound password hashing work and slow repeated guesses within a process."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._failures: list[float] = []

    async def check(self, verify: Callable[[], bool]) -> None:
        async with self._lock:
            now = time.monotonic()
            self._failures = [at for at in self._failures if now - at < 60]
            if len(self._failures) >= 5:
                raise AuthError(429, "Too many wrong tries. Wait a minute.")
            if not await asyncio.to_thread(verify):
                self._failures.append(now)
                raise AuthError(401, "Wrong password or setup code.")


def _password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def _code_digest(code: str) -> bytes:
    return hashlib.sha256(code.encode()).digest()


class AdminAuth:
    """Store the password hash and the active setup code digest beside service data."""

    def __init__(self, data_dir: Path) -> None:
        self._path = Path(data_dir) / "admin.db"

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=10)

    def _issue_code(self, *, reset: bool = False) -> str | None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS admin_auth (id INTEGER PRIMARY KEY CHECK (id = 1), "
                "salt BLOB, password_hash BLOB, setup_digest BLOB)"
            )
            db.execute("INSERT OR IGNORE INTO admin_auth (id) VALUES (1)")
            code = secrets.token_urlsafe(24)
            updated = db.execute(
                "UPDATE admin_auth SET salt = NULL, password_hash = NULL, setup_digest = ? "
                "WHERE id = 1 AND (password_hash IS NULL OR ?)",
                (_code_digest(code), reset),
            )
            return code if updated.rowcount else None

    async def log_setup_code(self, logger: logging.Logger) -> None:
        """Call once at startup. A restart rotates the code only if setup is pending."""
        if (code := await asyncio.to_thread(self._issue_code)) is not None:
            logger.warning("Admin setup code: %s", code)

    def needs_setup(self) -> bool:
        if not self._path.exists():
            return True
        with closing(self._connect()) as db:
            return db.execute("SELECT password_hash FROM admin_auth WHERE id = 1").fetchone()[0] is None

    def check_password(self, password: str) -> bool:
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD or not self._path.exists():
            return False
        with closing(self._connect()) as db:
            salt, digest = db.execute("SELECT salt, password_hash FROM admin_auth WHERE id = 1").fetchone()
        return digest is not None and hmac.compare_digest(digest, _password_digest(password, salt))

    def setup(self, code: object, password: object) -> bool:
        """Consume the code and install the password in one update, even across processes."""
        if not self.needs_setup():
            raise AuthError(409, "Admin setup is already complete.")
        if (not isinstance(password, str) or not MIN_PASSWORD <= len(password) <= MAX_PASSWORD
                or any(not " " <= char <= "~" for char in password) or password != password.strip()):
            raise AuthError(422, "Use 12 to 200 printable ASCII characters, with no spaces at either end.")
        if not isinstance(code, str) or len(code) != _SETUP_LENGTH or not code.isascii() or not self._path.exists():
            return False
        digest = _code_digest(code)
        with closing(self._connect()) as db, db:
            saved = db.execute("SELECT setup_digest FROM admin_auth WHERE id = 1").fetchone()[0]
            if saved is None or not hmac.compare_digest(saved, digest):
                return False
            salt = secrets.token_bytes(16)
            updated = db.execute(
                "UPDATE admin_auth SET salt = ?, password_hash = ?, setup_digest = NULL "
                "WHERE id = 1 AND password_hash IS NULL AND setup_digest = ?",
                (salt, _password_digest(password, salt), digest),
            )
            if not updated.rowcount:
                raise AuthError(409, "Admin setup changed. Refresh this page and use the latest code.")
        return True

    def reset_password(self) -> str:
        """Replace only the admin credential. Do not touch caller tokens or settings."""
        code = self._issue_code(reset=True)
        if code is None:
            raise RuntimeError("Could not issue a new setup code.")
        return code


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset a tool service admin password without deleting service data.")
    parser.add_argument("data_dir", type=Path, help="The running service's effective data directory")
    args = parser.parse_args()
    print("Admin setup code:", AdminAuth(args.data_dir).reset_password())


if __name__ == "__main__":
    main()
