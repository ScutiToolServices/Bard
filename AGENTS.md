# Bard

Text to speech: the package `scuti_bard` and the service `scuti_bard.service` (HTTP and MCP, port 29400, registered in
Citadel's Armory as the `bard` extension).

## Agent instructions
This file is the one instruction file for every coding agent; `CLAUDE.md` only imports it (`@AGENTS.md`). Edit this file, never `CLAUDE.md`.

## Commands (from this folder, managed by uv)
- Install: `uv sync --extra builtin --extra service` (on this machine set `UV_CACHE_DIR=D:/.uv-cache`)
- Test: `uv run --extra builtin --extra service pytest -q`
- Run: `run.bat run`, or `uv run python -m scuti_bard.service --dotenv`

The admin page, in `frontend/` (pnpm only): `pnpm dev` (port 29915, needs the service on 29400), `pnpm exec vitest run src/<file>.test.ts`, `pnpm build` (type check, writes `../src/scuti_bard/service/web`).

## Rules
- Follow the workspace skill `tool-service-build`: two build outputs, one built-in model, swappable connectors.
- Speech logic lives in the package (`src/scuti_bard/`). The service (`service/`) adds only HTTP, MCP, admin, tokens, settings and storage. The package never imports the service.
- `scuti_tts_paradee` is an optional extra: import it only inside functions. It is pinned to a commit in `pyproject.toml`.
- Nothing downloads during a request. Weights go to `<state folder>/models` through the admin button or `download()`.
- The `speech` slot: nothing saved means the built-in model; a saved address means `HttpConnector`, or `OpenAIConnector` when its API is OpenAI. Addresses and tokens are saved only on the admin page.
- Error messages hold no paths, addresses or tokens. Never read or print `.env`.
- Blocking IO runs through `asyncio.to_thread`; ffmpeg is an asyncio subprocess.
- The admin password is set on first run with a setup code from the log (`admin.db`, hashed). `/api` and `/mcp` answer 403 before that, then need a caller token. `run.bat` resets a lost password.
- `SERVICE_INTERNAL_TOKEN_FILE` (optional) names a file shared with Citadel. The token in it is accepted like a caller token, never before setup.
- `service/web/` is build output kept in git, because the image and the wheel ship it without Node. Never edit it; run `pnpm build` after a change in `frontend/` and commit both. The icon's source is `frontend/public/icon.png`.
- The look comes from `Templates/ConsoleTemplate`: `ui/`, `lib/`, `shell/` and `styles/` in `frontend/src/` are copies. Relative URLs only (ServiceHub proxies the page); no background darker than `#0f0f0f`.
- The admin password stays in `sessionStorage`, so a reload keeps the sign-in. The playground's token stays in page memory (`frontend/src/api/caller.ts`).
- `admin_api.py` and `tokens.py` started as copies shared with the old services. A shared package is planned when the next tool needs them.
- Behaviour changes update `README.md`, `deployment.md`, `docs/`, `.env.example`, this file and `CHANGELOG.md` together.
- Commit with `214214011+scutiii2@users.noreply.github.com`. Publish with `python tools/publish_live.py` only when asked.
