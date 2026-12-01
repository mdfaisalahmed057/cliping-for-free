# Contributing

Thanks for helping improve Clipping Studio. This project is a **noncommercial
source-available fork of SupoClip** (see [`LICENSE`](LICENSE) and
[`NOTICE`](NOTICE)). Contributions must be compatible with those terms.

## Quick setup

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

```bash
# macOS / Linux
./scripts/setup.sh
```

The setup script installs backend/frontend dependencies, generates a git-ignored
`.env`, and enables the pre-commit secret scanner. It is safe to re-run.

Manual steps and OAuth redirect URIs are in [`docs/setup.md`](docs/setup.md).

## Never commit secrets

- Keep every credential in `.env` (git-ignored) or `storage/` (git-ignored).
- Use `.env.example` for documenting **names only**, never real values.
- The pre-commit hook runs `python scripts/check_secrets.py --staged` and blocks
  `.env`, keys, databases, and common token formats.
- Enable it with `git config core.hooksPath .githooks` if it is not active.
- If you ever commit a real secret, rotate it first, then clean history.

## Before opening a pull request

```bash
cd backend
.venv/bin/python -m pytest -q          # or backend\.venv\Scripts\python.exe -m pytest -q

cd ../frontend
npm run build
```

- Keep changes focused and match the existing style.
- Add/update tests for behavior changes.
- Update `.env.example` and docs when adding configuration.
- Do not add generated media, models, fonts, or datasets without documenting
  their source and license in `NOTICE` / `SOURCES.md`.
- Do not add code copied from AGPL-3.0 projects (for example Postiz); clean-room
  implementations using official APIs only.

## Reporting security issues

Do **not** open a public issue. Use GitHub's private vulnerability reporting as
described in [`SECURITY.md`](SECURITY.md).

## License of contributions

By submitting a contribution you confirm you have the right to do so and agree
that it may be distributed under the project's license. Do not add code or assets
that carry incompatible terms.
