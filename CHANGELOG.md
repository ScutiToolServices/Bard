# Changelog

## Unreleased

- Deploy in `run.bat` no longer copies `.env` to the server. Set startup overrides in `.env` on the server itself.

## 3.2.0 - 2026-12-23

- The admin page is rebuilt in the look of the other consoles, with light and dark mode and a phone layout. Its pages are Overview, Playground, Models, Tokens, Connect and Settings. Usage is now on Overview, and Model connections is now Models; the old links still open them.
- The playground can send one request per line and play the results in order.
- When speech stops using a saved connection, the key of that connection is no longer copied to the new address.
- The admin page's source is in `frontend/`. The built page still ships in the package, so installing and running Bard needs no Node.

## 3.1.0 - 2026-12-15

- `SERVICE_INTERNAL_TOKEN_FILE`: a program sharing that file, such as Citadel, can call the service without a token made on the admin page. Admin setup still comes first.

## 3.0.0 - 2026-12-15

- Set the first admin password at `/admin/` with the one-time code from the startup log. Remove the old `SERVICE_ADMIN_PASSWORD` override; the service no longer reads it. The password hash stays in `admin.db` beside the caller token store.
- `/api` and `/mcp` block requests until setup is complete. After setup, callers need a token in `X-Internal-Token`, even on loopback. `/health` stays open.
- Choose **Reset the admin password** in `run.bat` or run the `reset-password` command to print a new setup code. Existing caller tokens, settings, connections and stored files are kept.
- Admin page inputs you must fill show an example. The playground text says the token is filled in for you.

## 2.1.0

- Speech can also come from OpenAI: choose the API and a model name on the Model connections page.

## 2.0.1

- The Docker image no longer holds uv's download cache, so it is smaller.

## 2.0.0

### Package and service

Bard is now a package (`scuti_bard`) with the service built on it (`scuti_bard.service`). Paradee runs inside Bard by
default, downloaded from the admin page; LocalRouter or a compatible server can replace it. Piper voices and the Piper
and Paradee model connections are removed, the default voice is `af_heart`, Python 3.12 is required, and the start
command is `python -m scuti_bard.service`.

## Unreleased before 2.0.0

### Neutral dark theme

The admin page's dark theme uses the neutral dark palette with the orange accent again, in place of the blue-navy one from the tabbed redesign. The light theme is unchanged.

### Service workspace

Admin now opens to a full-width Overview with live readiness, request activity by requester, service details and caller tokens. Use the tabs below the service name for Playground, settings, connections and access management.

### Copy works on plain http and inside a frame

The Copy buttons for a new token and for the addresses now fall back to a hidden text box when the browser refuses the clipboard API (plain http pages, framed pages such as ServiceHub). It is the same fallback the model services already had.

### Playground works behind a path-prefix proxy

The Try it panel built its request URLs from the page origin, so behind ServiceHub (`/s/<id>/`) it called the hub's root and got 404 Not Found. It now resolves routes against the service root (`../` from the admin page). Same-origin checking is unchanged.


### Playground: no token to paste, model picker, autoplay and batch

The playground signs in with a temporary caller token made from the admin session (named `playground (temporary)`, revoked on sign-out), so the service token field is gone. Choices such as voices load by themselves, and a strip above the form shows which models are connected. Services whose lookup reply carries `models` get a Model picker that narrows the choices. Operations with a text field and audio back get an Autoplay toggle and a "One request per line" toggle that sends each line as its own request and plays the results in order.

`GET /api/voices` now also returns `models` (voices grouped by Piper and Paradee) and answers 503 with a message, not 500, when no model service can be reached. One unreachable model no longer hides the other's voices.

### Model connections page redesign

Each model slot now shows its state first (saved connection, direct address, runs in this service, or not connected) with the address and whether a token is saved. Editing opens in place: pick a source (saved connection, direct address or in this service) and only the fields for that source appear. A slot that has not been connected opens its editor. Test connection also updates the slot's state. Saved connections are a table with credentials and the slots using them; Add connection opens the form only on request, and a connection in use has its Delete button disabled. The admin API is unchanged.

### Admin navigation

The admin page now has seven sidebar pages: Overview, Playground, Access tokens, Model connections, Runtime & settings, Usage and Connect & API. Overview reads live health and service status; links and browser history select pages. The sidebar collapses to an icon rail and remembers its display preference. Existing connections, tokens, settings and public Playground authentication keep their behavior.

### Breaking: callers use admin-page tokens, not `INTERNAL_API_TOKEN`

`INTERNAL_API_TOKEN` is no longer read. Set `SERVICE_ADMIN_PASSWORD`, open `/admin/`, make one token per caller on the new **Tokens** card (stored hashed in `tokens.json` in the data folder; sent in `X-Internal-Token`) and put it in the caller's configuration (Armory: the extension's `headers`). A token can carry a calls-per-minute limit and an expiry, and **Revoke** cuts a caller off at once. Without an admin password there are no checks, and the service refuses to start on a non-loopback host.

### Breaking: common service environment variables

Service-owned environment variables now use `SERVICE_*`. Old names are no longer read.
Rename old names once in your real `.env`, Compose `environment:` block, and CI/secret settings.

| Old name | New name |
|---|---|
| `BARD_ADMIN_PASSWORD` | `SERVICE_ADMIN_PASSWORD` |
| `BARD_BIND` | `SERVICE_BIND` |
| `BARD_DATA_DIR` | `SERVICE_DATA_DIR` |
| `BARD_FFMPEG` | `SERVICE_FFMPEG` |
| `BARD_HOST` | `SERVICE_HOST` |
| `BARD_MAX_CHARS` | `SERVICE_MAX_CHARS` |
| `BARD_MAX_CONCURRENT` | `SERVICE_MAX_CONCURRENT` |
| `BARD_PORT` | `SERVICE_PORT` |
| `BARD_QUOTA_MB` | `SERVICE_QUOTA_MB` |
| `BARD_TTL_HOURS` | `SERVICE_TTL_HOURS` |
| `BARD_VOICE` | `SERVICE_VOICE` |
| `BARD_WEB_DIR` | `SERVICE_WEB_DIR` |

- Default service port moves from 8090 to 29400. Update any explicit port in your real `.env`, saved model-service connections in `backends.json`, and browser or MCP client configurations once; model-service connection ports also move to the new model port blocks. Docker users who used the Compose default receive the new host and container ports together; explicit host-port overrides remain in effect until changed.
- Model connection labels, Docker CONNECT hosts and documentation use the purpose-prefixed model-service names. Update saved model-service connections to the renamed load balancer hosts using the current connection defaults.

- `run.bat` loads `.env` from the service folder for a local run: it passes `--dotenv`, the service prints which variable names it loaded (never the values), and a real environment variable still wins. A plain `uv run python -m src.run`, Docker and the tests never read `.env`.
- Untracked folders now start with `.` or `_`: `zip_versions/` is `_zip_versions/`. A local `voices`, `tem_code` or `zip_versions` folder from an older checkout needs renaming by hand.
- `run.bat` is now a menu (run the service, deploy, build the release ZIP) and `run.bat run|deploy|zip` skips it. `tools/deploy.bat`, `tools/make_zip.bat` and `tools/deploy.local.example.bat` are gone; the local deploy target is `tools/deploy.local.ini` (copy `tools/deploy.local.example.ini`).
- Admin page: **Connect to this service** card with the addresses other services can use (this page's address, same PC, Docker network, `host.docker.internal`) and every endpoint, each with a Copy button.
- Admin **Try it** panel sends real public API requests with a requester username, readable status/errors, latency, cancellation, media/text results and redacted curl. Auth choice (b): the public token stays in memory, separate from admin auth; existing quotas, ownership and caches apply.
