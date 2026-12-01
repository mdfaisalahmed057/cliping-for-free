#!/usr/bin/env python3
"""Fail if staged/tracked files contain secrets or machine-private state.

Usage:
  python scripts/check_secrets.py --staged   # pre-commit: only staged blobs
  python scripts/check_secrets.py --all      # full working tree (tracked+untracked)

The checks are intentionally conservative. If a real secret was committed,
rotate it immediately; removing it from Git history is not enough.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_SCAN_BYTES = 8 * 1024 * 1024

SENSITIVE_NAMES = {
    "credentials.json",
    "client_secret.json",
    "client-secrets.json",
    "token.json",
    "tokens.json",
    "id_rsa",
    "id_ed25519",
}
SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".db", ".sqlite", ".sqlite3"}
SENSITIVE_DIRS = {".secrets", "secrets", "storage", "local_clips"}

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("OpenAI key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}\b")),
    ("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe live key", re.compile(r"\b[rs]k_live_[A-Za-z0-9]{20,}\b")),
    ("Discord webhook", re.compile(r"https://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]+")),
    ("Telegram bot token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]

GENERIC_ASSIGNMENT = re.compile(
    r"""(?ix)
    \b(api[_-]?key|secret(?:[_-]?key)?|client[_-]?secret|access[_-]?token|refresh[_-]?token|auth[_-]?token|password)\b
    \s*[:=]\s*
    ["']([^"'\s]{16,})["']
    """
)
PLACEHOLDER_HINTS = (
    "change-me",
    "changeme",
    "example",
    "your-",
    "your_",
    "placeholder",
    "dummy",
    "sample",
    "fake",
    "test",
    "xxxx",
    "****",
    "process.env",
    "os.getenv",
    "${",
    "{{",
    "<",
)


def run_git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def is_sensitive_path(path: str) -> str | None:
    pure = Path(path)
    name = pure.name.lower()
    parts = {part.lower() for part in pure.parts[:-1]}
    if name == ".env" or (name.startswith(".env.") and name not in {".env.example", ".env.sample", ".env.template"}):
        return "environment file"
    if name in SENSITIVE_NAMES:
        return "credential/token file"
    if pure.suffix.lower() in SENSITIVE_SUFFIXES:
        return "local database or key material"
    if parts & SENSITIVE_DIRS:
        return "local secret/state directory"
    return None


def is_placeholder(value: str) -> bool:
    lowered = value.lower()
    return any(hint in lowered for hint in PLACEHOLDER_HINTS)


def scan_text(path: str, text: str) -> list[tuple[int, str, str]]:
    findings: list[tuple[int, str, str]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        for label, pattern in PATTERNS:
            for match in pattern.finditer(line):
                if not is_placeholder(match.group(0)):
                    findings.append((line_number, label, match.group(0)))
        # Generic assignments are noisy in test fixtures; strong patterns still run there.
        if "/tests/" in f"/{path}" or Path(path).name.startswith("test_"):
            continue
        for match in GENERIC_ASSIGNMENT.finditer(line):
            value = match.group(2)
            if not is_placeholder(value):
                findings.append((line_number, "hard-coded credential", value))
    return findings


def redact(value: str) -> str:
    return value[:6] + "…" if len(value) > 6 else "***"


def iter_staged() -> list[tuple[str, bytes]]:
    names = run_git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split(b"\0")
    items: list[tuple[str, bytes]] = []
    for raw in names:
        if not raw:
            continue
        path = raw.decode("utf-8", "replace")
        try:
            items.append((path, run_git("show", f":{path}")))
        except subprocess.CalledProcessError:
            continue
    return items


def iter_all() -> list[tuple[str, bytes]]:
    names = run_git("ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0")
    items: list[tuple[str, bytes]] = []
    for raw in names:
        if not raw:
            continue
        path = raw.decode("utf-8", "replace")
        file_path = ROOT / path
        try:
            if file_path.stat().st_size > MAX_SCAN_BYTES:
                continue
            items.append((path, file_path.read_bytes()))
        except OSError:
            continue
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true", help="scan only staged content")
    group.add_argument("--all", action="store_true", help="scan tracked and untracked files")
    args = parser.parse_args()

    items = iter_staged() if args.staged else iter_all()
    failed = False
    for path, data in items:
        reason = is_sensitive_path(path)
        if reason:
            print(f"BLOCKED {path}: {reason}", file=sys.stderr)
            failed = True
            continue
        if b"\0" in data[:4096]:
            continue
        text = data.decode("utf-8", "replace")
        for line_number, label, value in scan_text(path, text):
            print(f"{path}:{line_number}: possible {label}: {redact(value)}", file=sys.stderr)
            failed = True

    if failed:
        print(
            "\nCommit blocked: remove the listed secret/state, rotate any real credential,"
            "\nand put sensitive values in .env (which is git-ignored).",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
