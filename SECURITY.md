# Security Policy

Clipping Studio is designed as a **local-first** studio. By default it binds to
`127.0.0.1`, uses `LOCAL_AUTO_LOGIN=true`, and keeps every credential, upload,
database and OAuth token on the machine that runs it.

## Where sensitive data lives

| Data | Location | Ignored by Git |
| --- | --- | --- |
| API keys, OAuth app credentials | `.env` in the repo root | yes |
| JWT signing secret | `JWT_SECRET` in `.env`, else `storage/.jwt_secret` | yes |
| OAuth token encryption secret | `ENCRYPTION_KEY` in `.env`, else `storage/.encryption_key` | yes |
| Encrypted social OAuth tokens | `storage/clipping.db` | yes |
| Uploaded / rendered media | `storage/` | yes |
| Frontend API URL override | `frontend/.env.local` | yes |

`storage/` and `.env` are listed in `.gitignore`. A pre-commit hook
(`.githooks/pre-commit` → `scripts/check_secrets.py`) blocks accidental commits
of environment files, keys, databases, and common token formats.

Run the scanner manually at any time:

```bash
python scripts/check_secrets.py --all
```

## Important: do not expose the local defaults

`LOCAL_AUTO_LOGIN=true` hands out a session for the local studio user without a
password. It is convenient on a laptop and **unsafe on any shared or public
network**. Before exposing the app beyond `127.0.0.1`:

1. Set `LOCAL_AUTO_LOGIN=false`.
2. Set strong, unique `JWT_SECRET` and `ENCRYPTION_KEY` values.
3. Keep `BACKEND_HOST=127.0.0.1` behind a reverse proxy / VPN, use HTTPS, and
   restrict CORS to your real frontend origin.
4. Restrict filesystem permissions on `storage/` to your OS user.
5. Rotate every API/OAuth credential that was ever used with auto-login enabled.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Use the
repository's **Security → Advisories → Report a vulnerability** form (GitHub
private vulnerability reporting) so a fix can be prepared before disclosure.

Include: affected version/commit, reproduction steps, impact, and any suggested
fix. Please give a reasonable window to respond before public disclosure.

## If a secret was committed

1. Rotate/revoke the credential **immediately** at the provider.
2. Remove it from the current tree and from Git history
   (for example with `git filter-repo`), then force-push.
3. Check provider audit logs for unexpected use.
4. Assume the secret is public from the moment it was pushed.

## Scope / known limitations

- Video downloads and OAuth calls go to third-party services. Review their
  terms and privacy policies before connecting accounts.
- FFmpeg/yt-dlp process local files and URLs. Do not feed untrusted media to a
  machine that holds unrelated sensitive data.
- The app has no telemetry and makes no outbound calls except to the AI,
  transcription, social, and download providers you configure.
