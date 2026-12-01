# API Documentation

Base URL: `http://localhost:8000` (configurable via `BACKEND_URL`).
All endpoints except `/health`, `/api/auth/register`, `/api/auth/login`, `/api/social/callback/{platform}`, and `/api/public/media/...` require `Authorization: Bearer <jwt>`.

## Authentication
- `POST /api/auth/register` — `{ email, name, password }` → `{ access_token, user }`
- `POST /api/auth/login` — `{ email, password }` → `{ access_token, user }`
- `GET /api/auth/me` — Current user profile

## Dashboard & Settings
- `GET /api/dashboard/stats` — Totals (`projects`, `clips`, `published`, `failed`, `connected_accounts`), `recent_projects`, `recent_publishing`
- `GET /api/settings` — Non-secret runtime configuration & social provider readiness

## Big Video Chunked Uploads
- `POST /api/uploads/init` — `{ filename, total_size, total_chunks }` → `{ upload_id, ... }`
- `POST /api/uploads/chunk` — `multipart/form-data` (`upload_id`, `chunk_index`, `chunk`)
- `POST /api/uploads/complete` — `{ upload_id }` → `{ file_path, filename, file_size_bytes }`
- `POST /api/uploads/direct` — Direct single-request upload for smaller files

## Clip Generation Jobs
- `POST /api/jobs` — Create clip project (`source_mode`: `file | url | live_stream`, `url` or `uploaded_file_path`, `max_clips`, `clip_length`, `max_seconds`, `output_format`, `add_subtitles`, `reuse_transcript`, `instructions`, `live_capture_seconds`, `live_from_start`)
- `GET /api/jobs` — List user's projects
- `GET /api/jobs/{project_id}` — Poll project status, progress %, and generated clips

## Clip Library
- `GET /api/clips` — List user's generated clips
- `GET /api/clips/{clip_id}` — Clip metadata
- `PATCH /api/clips/{clip_id}` — Update `{ title, description, hashtags }`
- `DELETE /api/clips/{clip_id}` — Delete clip file, thumbnail, and DB record
- `GET /api/clips/{clip_id}/file` — Stream MP4 (or `?download=true` for attachment)
- `GET /api/clips/{clip_id}/thumbnail` — JPEG thumbnail
- `POST /api/clips/{clip_id}/regenerate-metadata` — Regenerate AI title, description, and tags

## Multi-Account Social Connections
- `GET /api/social/providers` — Provider configuration status (`youtube`, `instagram`, `x`)
- `GET /api/social/accounts` — List all connected channels/accounts for current user
- `GET /api/social/connect/{platform}` — Initiate OAuth flow (`?token=<jwt>` for popup)
- `GET /api/social/callback/{platform}` — OAuth callback (exchanges code, stores encrypted credentials)
- `DELETE /api/social/accounts/{account_id}` — Revoke & disconnect account

## Multi-Platform Publishing Studio & History
- `POST /api/publish` — `{ clip_id | uploaded_file_path, title, description, hashtags, privacy_level, account_ids, scheduled_for, idempotency_key, use_clip_thumbnail }`
- `GET /api/publish/jobs` — Publishing history with per-destination `results`
- `GET /api/publish/jobs/{job_id}` — Poll single publishing job & per-platform progress
- `POST /api/publish/results/{result_id}/retry` — Retry a failed destination
- `POST /api/publish/jobs/{job_id}/cancel` — Cancel a pending/scheduled job

