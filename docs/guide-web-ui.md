# Bard: the admin web UI

## Admin setup

Open `http://127.0.0.1:29400/admin/` and enter the `Admin setup code` from the startup log to set the first password. For Docker, read the log with `docker compose logs bard`. Keep the code private. Then sign in with the password you set.

The password hash lives in `admin.db` beside the caller token store. Keep the state folder or Docker volume when upgrading. Upgrading from 2.x requires setup once; existing tokens, settings, connections and files stay in place.

To run `reset-password` on Windows, choose **Reset the admin password** in `run.bat` (`run.bat reset`). For a running Docker service, select Docker in the reset menu or run this in its Compose directory:

```bash
docker compose exec bard python -m scuti_bard.service.reset_password
```

Reload `/admin/` and enter the new setup code from the command output. This clears only the admin password. If the service restarts before setup completes, use the latest code from the startup log instead.

`/api` and `/mcp` stay closed until setup is complete. Then each caller must send a token from **Tokens** in `X-Internal-Token`, even on loopback. `/health` does not need a token.

## Pages

The sidebar opens each page; on a phone it becomes a bar at the bottom. Every page has its own address, so links and the browser's Back and Forward work. The old links `#backends` and `#usage` still open **Models** and **Overview**. The theme button switches between light and dark; **Settings** > **Appearance** also has **System**, which follows your device.

| Page | What it does |
|---|---|
| Overview (`#/overview`) | Whether speech is ready, requests per user since the service started, service details |
| Playground (`#/playground`) | Sends real requests and plays the audio |
| Models (`#/models`) | Downloads the built-in model, chooses the speech model, keeps saved connections |
| Tokens (`#/tokens`) | Creates and revokes access tokens |
| Connect (`#/connect`) | Addresses and endpoints for other programs, with Copy buttons |
| Settings (`#/settings`) | Speech and storage options, appearance |

The sign-in lasts until you sign out or close the browser tab. A reload keeps it.

## Overview

The top card says whether Bard can speak, and why not when it cannot. Ready means the built-in model is downloaded, or the connected server answers with a speech model. Usage is kept in memory and starts again from zero when the service restarts.

## Models

The **Speech** card shows the model in use. With nothing saved, Bard runs its built-in Paradee model. **Download built-in model** fetches its weights once; no request downloads them.

To use another model, change the speech model and choose a saved connection, or enter an address: LocalRouter or a compatible server, or OpenAI. OpenAI needs a model name, and its address may stay blank. **Test connection** names the server's active speech model. Then press **Save**. A server does not say which voices it has, so list them under **Connected server voices** in **Settings**.

**Saved connections** keep an address and its key under a name. A change to a connection applies wherever it is used, and a connection in use cannot be deleted. Keys are stored in the state folder and never shown again.

## Tokens

Make one token per program that calls Bard. Enter a name, optionally a limit of calls a minute and an expiry in days, and press **Create token**. The token is shown once: copy it into the program's configuration (for Armory, the extension's `X-Internal-Token` header). The revoke button on a card cuts that program off at once. Tokens are stored as hashes in `tokens.json` beside `settings.json`.

## Connect

This page lists the addresses other programs can use: the address you opened the page with, the same PC (`127.0.0.1`), and a Docker container calling this PC (`host.docker.internal`). Below them is every endpoint. Calls need a token from **Tokens** in `X-Internal-Token`; the HTTP routes also need `X-Requester-Username`.

## Settings

Saved settings replace the starting values. Resetting an option removes its saved value. Options marked as needing a restart apply after the service restarts; the others apply at once.

## Playground

1. Enter the text, choose a voice and a user name. The user name owns the audio, and its storage limit applies.
2. Turn on **One request per line** to send each line as its own request. Turn on **Play by itself** to play the results in order.
3. Press **Speak**. **Stop** ends the running request and leaves out the lines not sent yet.
4. Each result shows its status, time and audio. An error shows the HTTP status and the service's message. **Answer as JSON** and **Same request with curl** open below; the token in the curl command is a placeholder.

The requests go to the public routes (`POST /api/speak`, then `GET /api/files/{file_id}`) with the same limits, storage and cache as any other program. **Stop** does not undo work the service has already accepted.

The page makes its own access token, named `playground (temporary)`. It is held only in page memory and removed when you sign out or close the page. A temporary token left behind, for example after a crash, can be revoked under **Tokens**.
