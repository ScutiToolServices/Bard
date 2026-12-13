"""Launch Bard with `python -m scuti_bard.service`."""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from .app import build_app
from .config import load_settings
from .runtime import load_env_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve Bard over HTTP and MCP.")
    parser.add_argument("--dotenv", action="store_true", help="Load .env.local then .env from the working directory.")
    if parser.parse_args().dotenv:
        for name in (".env.local", ".env"):
            path = Path.cwd() / name
            if path.is_file():
                load_env_file(path)

    settings = load_settings()
    if settings.exposed_without_auth:
        parser.exit(1, "Bard refuses to start: an exposed bind requires SERVICE_ADMIN_PASSWORD.\n")
    uvicorn.run(build_app(settings), host=settings.host, port=settings.port, log_level="info")


if __name__ == "__main__":
    main()
