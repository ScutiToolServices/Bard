# Bard: Docker on this PC

## Requirements

- Docker with Compose v2.
- The external `citadel_core` network, so Armory and ember_api can reach Bard.

## Settings

In `.env` next to `docker-compose.yml` (copy `.env.example`):

| Variable | Default | Effect |
|---|---|---|
| `SERVICE_ADMIN_PASSWORD` | none | Required. Unlocks `/admin/` and turns token checks on. |
| `SERVICE_PORT` / `SERVICE_BIND` | `29400` / `0.0.0.0` | Published port and the address it listens on. |
| `BUILTIN` | `1` | `0` builds a smaller image without the built-in model; connect a server instead. |

Everything else is set on the admin page. See [guide-web-ui.md](guide-web-ui.md).

## Start

```bash
docker compose up -d --build
curl http://127.0.0.1:29400/health
```

Then open `/admin/`, press **Download built-in model**, and make tokens for your callers. To use LocalRouter on this PC
instead, save `http://host.docker.internal:29656` and its token under **Model connections**.

## Updating

`docker compose up -d --build`. Settings, the downloaded model, connections and audio live in the data volume.

## Problems

| Symptom | Likely cause |
|---|---|
| "Speech is unavailable" | The built-in model is not downloaded, or the connected server cannot be reached. |
| 401 | No token in `X-Internal-Token`, or a wrong or revoked one. |
| The service refuses to start | `SERVICE_ADMIN_PASSWORD` is empty. |
