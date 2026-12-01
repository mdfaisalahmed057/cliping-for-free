#!/usr/bin/env bash
# One-shot local setup for Clipping Studio on macOS/Linux. Safe to re-run.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Clipping Studio setup"
echo "repo: $ROOT"

if [[ ! -f backend/requirements.txt ]]; then
  echo "error: backend/requirements.txt not found; run this from the repository root" >&2
  exit 1
fi

# --- Python virtualenv -------------------------------------------------------
PYTHON=""
for candidate in python3.12 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done
if [[ -z "$PYTHON" ]]; then
  echo "error: Python 3.11+ is required" >&2
  exit 1
fi

if [[ ! -x backend/.venv/bin/python ]]; then
  echo "==> Creating Python virtualenv (backend/.venv)"
  "$PYTHON" -m venv backend/.venv
fi

echo "==> Installing backend dependencies"
backend/.venv/bin/python -m pip install --upgrade pip
backend/.venv/bin/python -m pip install -r backend/requirements.txt

# --- Local configuration -----------------------------------------------------
echo "==> Generating local .env (secrets are never printed)"
backend/.venv/bin/python scripts/generate_env.py

if [[ ! -f frontend/.env.local ]]; then
  cp frontend/.env.example frontend/.env.local
  echo "==> Created frontend/.env.local"
fi

# --- Frontend ----------------------------------------------------------------
echo "==> Installing frontend dependencies"
if [[ -f frontend/package-lock.json ]]; then
  (cd frontend && npm ci)
else
  (cd frontend && npm install)
fi

# --- Git safety --------------------------------------------------------------
if [[ -d .git ]]; then
  chmod +x .githooks/pre-commit scripts/*.sh
  git config core.hooksPath .githooks
  echo "==> Enabled secret-scanning pre-commit hook"
fi

# --- Preflight checks --------------------------------------------------------
if command -v ffmpeg >/dev/null 2>&1; then
  echo "==> ffmpeg found"
else
  echo "WARNING: ffmpeg is not on PATH. Install it before rendering clips:" >&2
  echo "  macOS:  brew install ffmpeg" >&2
  echo "  Debian: sudo apt install ffmpeg" >&2
fi

cat <<'EOF'

Setup complete.
1. Edit .env and add your AI/transcription/social API keys.
2. Backend:  cd backend && .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
3. Frontend: cd frontend && npm run dev
4. Open http://localhost:3000

Security: keep LOCAL_AUTO_LOGIN=true only on your own machine. Set it to false
and configure JWT_SECRET before exposing the app to a network.
EOF
