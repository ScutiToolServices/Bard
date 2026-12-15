# Bard

Text to speech, built two ways from one repository:

| Output | Import | What it is |
|---|---|---|
| Package | `scuti_bard` | Markdown cleanup, speaking and connectors, for your own Python code |
| Service | `scuti_bard.service` | HTTP and MCP on port 29400, admin page, tokens, stored audio, Docker |

The built-in model is [Paradee](https://github.com/ScutiModelLibraries/scuti_tts_paradee), run on the CPU, with four
voices: `af_heart` (default), `bf_isabella`, `am_puck`, `bm_fable`. It can be swapped for LocalRouter (or any server
with the same speech API) or OpenAI.

Python 3.12 or newer. MP3 output needs `ffmpeg`.

## Package

```bash
uv add "scuti-bard[builtin] @ git+https://github.com/ScutiToolServices/Bard.git"
```

```python
import asyncio
from pathlib import Path

from scuti_bard import Bard


async def main() -> None:
    bard = Bard(models_dir="models")
    await bard.download()  # once; speaking never downloads by itself
    speech = await bard.speak("Hello from Bard.", "am_puck")  # WAV; format="mp3" needs ffmpeg
    Path("hello.wav").write_bytes(speech.audio)


asyncio.run(main())
```

Use another model by passing a connector. Leave out `[builtin]` if you only do this.

```python
from scuti_bard import Bard, HttpConnector

bard = Bard(HttpConnector("http://127.0.0.1:29656", token="...", voices=["af_heart"]))
```

`HttpConnector` calls `POST /v1/audio/speech` and `GET /v1/models` with `Authorization: Bearer <token>`. Any object with
`voices`, `synthesize`, `identity` and `ready` (see `SpeechConnector`) works too.

`OpenAIConnector(model, key)` speaks with OpenAI. Its voices are OpenAI's (`alloy` and others); Paradee's names do not
apply.

Errors are `TextRejected`, `VoiceUnavailable` and `EngineFailed`, all subclasses of `BardError`.

## Run the service

1. Nothing to configure: `.env` is optional and holds no password.
2. `run.bat run` (or `uv sync --extra builtin --extra service`, then `uv run python -m scuti_bard.service --dotenv`).
3. Open `http://127.0.0.1:29400/admin/`, enter the setup code from the startup log, choose an admin password, press **Download built-in model**, and make a token under **Access tokens**.

To use another model, save its address and token under **Model connections** and list its voices in the **Connected
server voices** setting. Clear the connection to go back to the built-in one.

## Admin page

Sign in at `http://127.0.0.1:29400/admin/` with the password you chose at first run. It downloads the built-in model, makes access tokens, saves model connections, edits settings, shows usage and sends test requests. See the [web UI guide](docs/guide-web-ui.md) for each card and [admin setup](docs/guide-web-ui.md#admin-setup) for `reset-password`.

### Tools and routes

| Call | Purpose |
|---|---|
| `tool_bard_speak` | Turn text into an MP3 owned by the asking user. |
| `tool_bard_listVoices` | List the voices and the default. |
| `POST /api/speak` | `{text, voice?}` to `{file_id, duration_s, voice}`. |
| `GET /api/voices` | `{voices, models}`. |
| `GET /api/files/{file_id}` | The MP3, for its owner only. |
| `GET /health` | No token. `ready` is false until the model is downloaded or a server is reachable. |

`/mcp` and `/api/*` need a token in `X-Internal-Token`; the HTTP routes also need `X-Requester-Username`.

A program that shares a volume with the container can use one shared token instead: set `SERVICE_INTERNAL_TOKEN_FILE` to a path. The service writes a random token there on first start and accepts it in `X-Internal-Token` after admin setup, with no rate limit. It is not listed on the admin page. Citadel uses this.

### Settings

| Variable | Default | Purpose |
|---|---|---|
| `SERVICE_HOST` / `SERVICE_PORT` | `127.0.0.1` / `29400` | Listen address. |
| `SERVICE_DATA_DIR` | `.data` in the working folder | Settings, tokens, weights and audio. |
| `SERVICE_VOICE` / `SERVICE_VOICES` | `af_heart` / the four above | Default voice; voices of a connected server. |
| `SERVICE_MAX_CHARS` | `5000` | Longest text after Markdown is stripped. |
| `SERVICE_TTL_HOURS` / `SERVICE_QUOTA_MB` | `24` / `200` | How long audio is kept; storage per user. |
| `SERVICE_MAX_CONCURRENT` / `SERVICE_FFMPEG` | `1` / `ffmpeg` | Jobs at once; ffmpeg program. |

All but the first three can also be changed on the admin page.

## Tests

```bash
uv run --extra builtin --extra service pytest -q
```

## Upgrading from 1.x

- Piper voices are gone. A request for one is refused; the default is now `af_heart`.
- Saved Piper and Paradee connections are ignored.
- Start with `python -m scuti_bard.service` instead of `python -m src.run`.

## Documentation

- [Purpose](docs/purpose.md)
- [Deployment](deployment.md)
- [Changelog](CHANGELOG.md)
- [Docker on this PC](docs/guide-docker-same-device.md)
- [Docker on another machine](docs/guide-docker-deployment-device.md)
- [Run without Docker](docs/guide-no-docker-same-device.md)
- [Web UI](docs/guide-web-ui.md)
