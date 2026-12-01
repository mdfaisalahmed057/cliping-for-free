# Local Setup & Execution Guide

## Prerequisites

- **Python 3.11+** (3.12 recommended) with `pip`
- **Node.js 20+** and `npm`
- **FFmpeg & FFprobe** on `PATH` (`ffmpeg -version` must work)
  - Windows: `winget install Gyan.FFmpeg` or `choco install ffmpeg`
  - macOS: `brew install ffmpeg`
  - Debian/Ubuntu: `sudo apt install ffmpeg`
- Optional: **PostgreSQL** for a multi-user deployment (SQLite is the default)

## 1. Automated setup

From the repository root:

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

```bash
# macOS / Linux
./scripts/setup.sh
```

The script:

1. creates `backend/.venv` and installs `backend/requirements.txt`;
2. runs `python scripts/generate_env.py`, which writes a git-ignored `.env` with
   strong random `JWT_SECRET` and `ENCRYPTION_KEY` values;
3. creates `frontend/.env.local` and runs `npm ci` / `npm install`;
4. enables the secret-scanning pre-commit hook
   (`git config core.hooksPath .githooks`).

## 2. Configure `.env`

If you did not run the setup script:

```bash
cp .env.example .env
python scripts/generate_env.py      # refuses to overwrite an existing .env
```

Edit `.env` and add at least the keys for your pipeline:

| Purpose | Variables |
| --- | --- |
| Transcription | `TRANSCRIPTION_PROVIDER=assemblyai` + `ASSEMBLY_AI_API_KEY`, or `whisper` |
| Moment detection / titles | `LLM=...` plus the matching provider key (`OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `GROQ_API_KEY`, …) |
| YouTube uploads | `YOUTUBE_OAUTH_CLIENT_ID`, `YOUTUBE_OAUTH_CLIENT_SECRET` |
| Instagram | `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, plus a public HTTPS `PUBLIC_MEDIA_BASE_URL` |
| X / Twitter | `X_CLIENT_ID`, `X_CLIENT_SECRET`, `X_API_KEY`, `X_API_SECRET` |

`.env` is git-ignored. Use `.env.example` to discover every supported variable;
never put real values there.

### Security defaults

`LOCAL_AUTO_LOGIN=true` issues a session for the local studio user without a
password. Keep it for laptop-only use. Before exposing the app on a network:

- set `LOCAL_AUTO_LOGIN=false`;
- keep generated `JWT_SECRET` / `ENCRYPTION_KEY` (or set your own strong values);
- bind to `127.0.0.1` behind a VPN/reverse proxy with HTTPS;
- restrict `STORAGE_DIR` permissions to your OS user.

See [`../SECURITY.md`](../SECURITY.md).

## 3. Social OAuth redirect URIs

Register these in the provider consoles:

- **YouTube** (Google Cloud Console): `http://localhost:8000/api/social/callback/youtube`
- **Instagram** (Meta Developer App): `http://localhost:8000/api/social/callback/instagram`
  (plus a public HTTPS `PUBLIC_MEDIA_BASE_URL` so Meta can fetch the MP4)
- **X / Twitter** (X Developer Portal): `http://localhost:8000/api/social/callback/x`

## 4. Start the backend

```bash
cd backend
# macOS / Linux
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Windows (PowerShell / cmd)
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Verify: `curl http://127.0.0.1:8000/health`

## 5. Start the frontend

```bash
cd frontend
npm run dev
```

Open <http://localhost:3000>. Create a local studio account (or use the
auto-login session) and start generating clips.

## 6. Tests

```bash
cd backend
.venv/bin/python -m pytest -q
# Windows: .venv\Scripts\python.exe -m pytest -q
```

FFmpeg-dependent tests are skipped automatically when `ffmpeg` is not on `PATH`.
The editor render test is skipped when the optional `storage/fx_library` audio
pack is not installed.

## 7. Keeping secrets out of Git

```bash
python scripts/check_secrets.py --all    # scan tracked + untracked files
git config core.hooksPath .githooks      # enable the pre-commit hook
```

The hook blocks `.env` files, keys, local databases, and common token formats.
If a real secret ever reaches Git, rotate it immediately first, then clean the
history.
