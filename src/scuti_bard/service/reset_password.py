"""Forgotten admin password: `python -m scuti_bard.service.reset_password`."""

from __future__ import annotations

import argparse
from pathlib import Path

from .admin_auth import AdminAuth
from .config import load_settings
from .runtime import load_env_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset the Bard admin password without deleting service data.")
    parser.add_argument("--dotenv", action="store_true", help="Load .env.local then .env from the working directory.")
    if parser.parse_args().dotenv:
        for name in (".env.local", ".env"):
            path = Path.cwd() / name
            if path.is_file():
                load_env_file(path)
    settings = load_settings()
    print("Admin setup code:", AdminAuth(settings.state_dir).reset_password())


if __name__ == "__main__":
    main()
