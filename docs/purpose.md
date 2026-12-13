# Purpose

**Kind:** text → speech (WAV or MP3)

**Tags:** `cpu`, `mcp`, `http`, `ffmpeg`

| | |
|---|---|
| Input | Text (Markdown is stripped, up to 5000 cleaned characters) and an optional voice. |
| Output | Package: WAV or MP3 bytes. Service: an MP3 owned by the asking user. |
| Needs | Nothing else: the built-in Paradee model once downloaded. Optionally LocalRouter or a compatible server. |
| Runs on | CPU. |

**Use for:** reading text aloud, from your own code or an Ember or Citadel agent.
**Not for:** voice cloning (see `Mimic`), speech recognition (see `Scribe`).
