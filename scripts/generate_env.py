#!/usr/bin/env python3
"""Create a local `.env` with strong, machine-specific secrets.

The generated file is git-ignored. It is safe to re-run with `--force`, but that
rotates local secrets and will invalidate existing local sessions / encrypted
OAuth tokens.
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / ".env.example"
TARGET = ROOT / ".env"
STORAGE = ROOT / "storage"


def _token(nbytes: int = 48) -> str:
    return secrets.token_urlsafe(nbytes)


def _set_value(text: str, key: str, value: str) -> str:
    lines = text.splitlines()
    replaced = False
    for index, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[index] = f"{key}={value}"
            replaced = True
            break
    if not replaced:
        lines.append(f"{key}={value}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite an existing .env (rotates JWT and encryption secrets)",
    )
    args = parser.parse_args()

    if not TEMPLATE.is_file():
        print(f"error: template not found: {TEMPLATE}", file=sys.stderr)
        return 1
    if TARGET.exists() and not args.force:
        print(f"refusing to overwrite existing {TARGET} (use --force to rotate)")
        return 0

    STORAGE.mkdir(parents=True, exist_ok=True)
    text = TEMPLATE.read_text(encoding="utf-8")
    text = _set_value(text, "JWT_SECRET", _token(48))
    text = _set_value(text, "ENCRYPTION_KEY", _token(48))
    # Absolute path: works whether uvicorn is launched from the repo root or backend/.
    db_path = (STORAGE / "clipping.db").as_posix()
    text = _set_value(text, "DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    text = _set_value(text, "STORAGE_DIR", STORAGE.as_posix())

    TARGET.write_text(text, encoding="utf-8", newline="\n")
    try:
        os.chmod(TARGET, 0o600)
    except OSError:
        pass

    print(f"wrote {TARGET}")
    print("secrets: generated JWT_SECRET and ENCRYPTION_KEY (values not printed)")
    print("next: fill in your API keys, then start the backend and frontend")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
