# Clipping Studio

Standalone, local-first AI video clipping and multi-platform social publishing
application. It turns long videos, live streams, and large uploads into
captioned vertical clips and can publish them to multiple social accounts.

> **Local-first:** by default the backend binds to `127.0.0.1`, uses automatic
> local login, and keeps all credentials, uploads, and OAuth tokens on your
> machine. Read [`SECURITY.md`](SECURITY.md) before exposing it to a network.

## Features

- **AI Clipping Pipeline**: Video URL (`yt-dlp`), **Live Stream URL** (bounded
  capture + ended live VODs), and **Big Video** chunked browser uploads (up to
  15+ GB) with AssemblyAI/Whisper transcription, PydanticAI virality scoring,
  YuNet 9:16 vertical reframing, and burned-in word-level subtitles.
- **Multi-Account Social Integration**: Connect multiple Google/YouTube
  channels, Instagram Business/Creator accounts, and X (Twitter) accounts with
  encrypted OAuth tokens at rest and automatic token refresh.
- **Publishing Engine**: Independent per-destination job tracking (`PENDING`,
  `PROCESSING`, `UPLOADING`, `PUBLISHED`, `FAILED`, `CANCELLED`), scheduled
  publishing, duplicate submission protection, and exponential backoff retries.
- **Dark Creator Studio UI**: Built with Next.js App Router and Tailwind CSS
  (`#090909` studio theme).

## Quick start

Prerequisites: **Python 3.11+**, **Node.js 20+**, and **FFmpeg** on `PATH`.

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

```bash
# macOS / Linux
./scripts/setup.sh
```

Then:

```bash
cp .env.example .env          # or let the setup script generate one
# edit .env and add your AI / transcription / social keys
```

```bash
# Terminal 1 — backend
cd backend
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
# Windows: .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — frontend
cd frontend
npm run dev
```

Open <http://localhost:3000>. Verify the API with
`curl http://127.0.0.1:8000/health`.

Full instructions (including OAuth redirect URIs and PostgreSQL/S3 options) are
in [`docs/setup.md`](docs/setup.md).

## Project layout

```text
backend/        FastAPI + SQLAlchemy + FFmpeg/OpenCV video pipeline
frontend/       Next.js App Router studio UI
docs/           Setup, architecture, API, and extraction notes
scripts/        Local setup, .env generation, secret scanner
.githooks/      Pre-commit secret-scanning hook
storage/        Local DB, uploads, clips, OAuth tokens (git-ignored)
```

## Security

- `.env`, `storage/`, keys, databases, and generated media are git-ignored.
- Run `python scripts/check_secrets.py --all` before publishing a mirror.
- `LOCAL_AUTO_LOGIN=true` is for your own laptop only. Set it to `false` and
  configure strong secrets before exposing the app.
- Report vulnerabilities privately; see [`SECURITY.md`](SECURITY.md).

## Publishing to GitHub

The repository is initialized on `main` with `origin` pointing at the GitHub
remote, and the first commit has been created locally. Verify and push:

```bash
python scripts/check_secrets.py --all    # must pass before pushing
git status --short                       # confirm no .env, keys, or storage files
git push -u origin main
```

For later changes, enable the bundled pre-commit secret scan with
`git config core.hooksPath .githooks` (the setup scripts do this automatically).

## Documentation

- [Setup & Execution Guide](docs/setup.md)
- [Architecture Overview](docs/architecture.md)
- [API Reference](docs/api.md)
- [Extraction Report](docs/extraction-report.md)
- [Contributing](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)

## Attribution & licensing

This project is a **modified version of SupoClip**:

> Based on SupoClip. [Original repository](https://github.com/FujiwaraChoki/supoclip) · [Official website](https://www.supoclip.com/)

The SupoClip-derived code and this combined work are distributed under the
**SupoClip Noncommercial Source License v1.1** (see [`LICENSE`](LICENSE) and
[`NOTICE`](NOTICE)). This is **source-available, not OSI open source**. It
permits noncommercial self-hosting and noncommercial forks with attribution, and
lets individual creators monetize clips for their own channels. Companies,
agencies, client work, and paid hosting require prior written permission from
Shiori LLC (support@supoclip.com).

Social publishing adapters for X/Twitter and the standalone multi-tenant
publishing engine were implemented independently. Bundled fonts and ML models
keep their own licenses; see [`NOTICE`](NOTICE) and
[`backend/app/video/fonts/SOURCES.md`](backend/app/video/fonts/SOURCES.md).
