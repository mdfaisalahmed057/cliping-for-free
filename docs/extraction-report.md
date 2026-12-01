# Extraction & Architecture Inspection Report

> **Scope**: Read-only inspection of the original `supoclip/` and `postiz-app/` source checkouts, plus the existing standalone local workflow (`supoclip/backend/local_clips_app.py` + `supoclip/frontend/local_clips_form.html`). Machine-specific paths were removed.
> **Verification Note**: Everything in Sections 1–5 is directly verified from repository files. Design recommendations and inferred gaps are explicitly marked as **Recommendation** or **Assumption / Gap**.

---

## 1. Existing Folder Structure

### A. SupoClip (`supoclip/`)
- `backend/` — FastAPI + ARQ + SQLAlchemy + FFmpeg/OpenCV + PydanticAI:
  - `backend/local_clips_app.py` — Standalone FastAPI server (port `8001`, no Docker/Postgres/Redis) serving `frontend/local_clips_form.html`.
  - `backend/scripts/make_clips_local.py` — CLI entry point for local clip generation.
  - `backend/src/local_clips.py` — Orchestration helpers (`validate_local_config`, `get_transcript`, `download_source`, `select_segments`, `render_clips`).
  - `backend/src/youtube_metadata.py` — LLM-generated YouTube Shorts title/description/tags (`generate_youtube_metadata`, `YouTubeMetadata`).
  - `backend/src/ai.py` — PydanticAI transcript analysis, windowing, virality scoring, and reranking.
  - `backend/src/config.py` — Environment-driven `Config` (`get_config()`).
  - `backend/src/youtube_utils.py`, `youtube_source.py`, `youtube_proxy.py` — `yt-dlp` downloading, byte budgets, section slicing.
  - `backend/src/stream_source.py` — Twitch/Kick VOD & clip downloading.
  - `backend/src/services/video_service.py` — `VideoService` (source resolution, transcription, AI analysis, `create_single_clip`).
  - `backend/src/media/` — `transcription.py`, `reframing.py`, `face_detection.py`, `captions.py`, `ffmpeg.py`, `source_limits.py`, `upload_limits.py`, `upload_ingest.py`, layout modules (`talking_head_layout.py`, `interview_layout.py`, `gaming_layout.py`, `reaction_layout.py`, `speaker_framing.py`).
  - `backend/src/social/` — Native social publishing providers (`base.py`, `registry.py`, `youtube.py`, `instagram.py`, `tiktok.py`).
  - `backend/src/api/routes/` — Full-app FastAPI routers (`tasks.py`, `media.py`, `social.py`, `editor.py`, `billing.py`, `teams.py`, etc.).
  - `backend/src/workers/` — ARQ worker & job queue (`tasks.py`, `job_queue.py`, `run_workers.py`).
- `frontend/` — Next.js 15 App Router + React 19 + Better Auth + Prisma + Stripe, plus `frontend/local_clips_form.html` (standalone single-file HTML UI).
- `docs/local-clips.md` — Documentation for `local_clips_app.py` and `make_clips_local.py`.
- `init.sql` — PostgreSQL schema for the full SupoClip app.
- `LICENSE` — SupoClip Noncommercial Source License v1.1.

### B. Postiz (`postiz-app/`)
- `apps/backend/` — NestJS API server (`integrations.controller.ts`, `no.auth.integrations.controller.ts`, `media.controller.ts`, `posts.controller.ts`, `public-api/routes/v1/public.integrations.controller.ts`).
- `apps/orchestrator/` — Temporal worker service (`post.workflow.v1.1.2.ts`, `refresh.token.workflow.ts`, `process.media.workflow.ts`, `post.activity.ts`, `integrations.activity.ts`).
- `apps/frontend/` — Next.js 16 App Router UI (`new-launch/`, `launches/`, `media/`, `integrations/social/[provider]/`).
- `apps/commands/` — CLI tasks (`refresh.tokens.ts`).
- `libraries/nestjs-libraries/src/` — `integrations/integration.manager.ts`, `integrations/social.abstract.ts`, `integrations/refresh.integration.service.ts`, `integrations/social/*.provider.ts` (`youtube.provider.ts`, `instagram.provider.ts`, `instagram.standalone.provider.ts`, `x.provider.ts`, etc.), `upload/` (`r2.uploader.ts`, `local.storage.ts`, `cloudflare.storage.ts`, `multer.stream.engine.ts`), `database/prisma/schema.prisma`.
- `LICENSE` — GNU AGPL-3.0.

---

## 2. Existing Working Workflow (`local_clips_app.py` + `local_clips_form.html`)

This is the exact script/web interface currently used to generate and publish clips:

1. **Startup**: `uvicorn local_clips_app:app --host 127.0.0.1 --port 8001` serves `supoclip/frontend/local_clips_form.html` at `GET /`.
2. **Clip Creation (`POST /api/jobs`)**:
   - Accepts `multipart/form-data` with `source_mode` (`file` or `url`), `file` (saved to `local_clips/uploads/<uuid>.<ext>`), or `url` (YouTube URL; explicitly rejects `/live/` URLs with HTTP 400).
   - Options: `max_clips`, `max_seconds`, `clip_length` (`auto|short|medium|long`), `output_format` (`vertical|vertical_fit|vertical_pan|vertical_split|original`), `caption_template`, `no_subtitles`, `reuse_transcript`, `instructions`, `quality`.
   - Runs `run_job()` in an `asyncio.create_task` background task, stored in an in-memory `jobs` dict.
   - Pipeline: `download_source()` (if URL) → `get_transcript()` → `select_segments()` → `render_clips()` → `generate_youtube_metadata()` + `_make_thumbnail()` (FFmpeg frame at 1s).
   - Frontend polls `GET /api/jobs/{job_id}` every 1200ms and renders `<video src="/output/{name}">` previews with editable YouTube Title, Description, Tags, Privacy, and Thumbnail fields.
3. **YouTube OAuth (`GET /api/youtube/connect` → `GET /api/youtube/callback`)**:
   - Frontend opens popup `/api/youtube/connect`.
   - Backend uses `get_provider("youtube", get_config())` (`YouTubeProvider` in `supoclip/backend/src/social/youtube.py`).
   - Callback exchanges `code`, calls `provider.fetch_profile(access_token)` (returns only `items[0]` from `youtube/v3/channels?part=snippet&mine=true`), and saves **a single token dict** to `local_clips/youtube_tokens.json` (`0o600`).
   - Popup posts `'youtube-connected'` to `window.opener` and closes.
4. **YouTube Publishing (`POST /api/youtube/upload`)**:
   - Frontend sends `FormData` (`name`, `title`, `description`, `tags`, `privacy`, optional `thumbnail` file or clip stem).
   - Backend loads `local_clips/youtube_tokens.json`, refreshes if expired (`_youtube_access_token`), builds `PublishRequest`, calls `provider.publish(access_token, publish_request)` via `asyncio.to_thread()` (resumable PUT upload to `https://www.googleapis.com/upload/youtube/v3/videos`), and optionally calls `_youtube_set_thumbnail_bytes()` (`thumbnails/set`).
   - Returns `{"id": ..., "url": "https://www.youtube.com/shorts/<id>", "thumbnail": bool}`.

**Key observation**: `local_clips_app.py` does **not** use Postiz at all — it uses SupoClip's own `supoclip/backend/src/social/youtube.py` (`YouTubeProvider`)!

---

## 3. Relevant Files, Classes, Functions & Endpoints

### A. Video Processing & AI Clipping (SupoClip)
| Capability | File | Key Symbols / Endpoints |
|---|---|---|
| Config & Env | `supoclip/backend/src/config.py` | `Config`, `get_config()` |
| URL Download (YouTube) | `supoclip/backend/src/youtube_utils.py`, `youtube_source.py` | `download_youtube_video()`, `yt-dlp` |
| Audio & Transcription | `supoclip/backend/src/media/transcription.py` | `_prepare_audio_for_transcription()`, `get_video_transcript()`, `load_cached_transcript_data()`, `cache_transcript_data()` (AssemblyAI, local `openai-whisper`, `yt-dlp` captions) |
| AI Moment Detection & Scoring | `supoclip/backend/src/ai.py` | `get_most_relevant_parts_by_transcript()`, `split_transcript_into_windows()`, `rerank_candidates()`, `ViralityAnalysis`, `TranscriptSegment`, `sanitize_hook_title()` |
| Clip Rendering & 9:16 Reframing | `supoclip/backend/src/services/video_service.py`, `media/reframing.py`, `media/face_detection.py` | `VideoService.create_single_clip()`, `render_reframed_clip_ffmpeg()`, `YuNetFaceDetector` (`face_detection_yunet_2023mar.onnx`), `detect_speaker_reframe_plan()` |
| Subtitles & Hooks | `supoclip/backend/src/media/captions.py` | `build_assemblyai_ass_subtitles()`, `build_hook_title_ass()`, `subtitles_filter_fragment()` |
| Source Limits & Normalization | `supoclip/backend/src/media/source_limits.py`, `upload_limits.py` | `normalize_source_media()`, `fit_within_1080p()` (1080p/60fps cap) |
| YouTube Metadata Gen | `supoclip/backend/src/youtube_metadata.py` | `generate_youtube_metadata()`, `YouTubeMetadata` |

### B. Social Publishing & OAuth (SupoClip `src/social/` vs Postiz `postiz-app/`)
- **SupoClip (`supoclip/backend/src/social/`)**:
  - `base.py`: `SocialProvider` ABC, `OAuthTokens`, `AccountProfile`, `PublishRequest`, `PublishResult`, `PostMetrics`, `SocialProviderError` (`retryable`, `reauth`, `rejected`, `outcome_unknown`), `redact()`, `ambiguous_outcome()`, `build_caption()`.
  - `youtube.py`: `YouTubeProvider` (Google OAuth 2.0 `offline` + `consent`, `channels?part=snippet&mine=true`, resumable `videos.insert`, `videos.list` metrics, token refresh & revocation).
  - `instagram.py`: `InstagramProvider` (Instagram API with Instagram Login v26.0, short→long-lived 60-day token, `refresh_access_token`, `REELS` container creation via `public_media_url`, polling `_wait_for_container`, `media_publish`).
  - `tiktok.py`: `TikTokProvider` (available if needed later).
- **Postiz (`postiz-app/`)**:
  - `libraries/nestjs-libraries/src/integrations/social/youtube.provider.ts`: `YoutubeProvider` (`channels.list({ mine: true })` for multi-channel selection, 8MB chunked resumable upload with `308` offset probing).
  - `libraries/nestjs-libraries/src/integrations/social/instagram.standalone.provider.ts` & `instagram.provider.ts`: Standalone Instagram Login vs Facebook Page-linked Instagram Business.
  - `libraries/nestjs-libraries/src/integrations/social/x.provider.ts`: `XProvider` using `twitter-api-v2` (OAuth 1.0a, chunked `media/upload/initialize` → 1MB `append` → `finalize` → `STATUS` poll).
  - `apps/orchestrator/src/workflows/post-workflows/post.workflow.v1.1.2.ts`: Temporal workflow with error classification (`RefreshToken`, `Disconnect`, `BadBody`, `PublishedWithError`) and proactive `refreshTokenWorkflow`.

---

## 4. Dependencies, Database & Environment Variables

### Dependencies
- **SupoClip Backend (Python ≥3.11)**: `fastapi`, `uvicorn`, `pydantic`, `pydantic-ai`, `assemblyai`, `openai-whisper`, `yt-dlp`, `opencv-python`, `numpy`, `srt`, `srt-equalizer`, `requests`, `python-dotenv`, `ffmpeg` (system binary). Full app also uses `sqlalchemy`, `asyncpg`, `alembic`, `arq`, `redis`, `boto3`.
- **Postiz (Node 22 / TypeScript)**: NestJS, Prisma, Temporal, Redis, `googleapis`, `twitter-api-v2`, `@uppy/*`, Next.js 16. (Not needed if we keep our standalone Python backend.)

### Database & Auth Requirements
- **Current `local_clips_app.py`**: No database, no user auth, in-memory `jobs` dict, single `local_clips/youtube_tokens.json` file.
- **Full SupoClip**: PostgreSQL (`users`, `sources`, `tasks`, `generated_clips`, `social_accounts`, `social_posts`, `social_oauth_states`) + Better Auth + Redis.
- **Target `clipping/` App (Recommendation)**: Database-driven entities (`User`, `Project`, `SourceVideo`, `Clip`, `SocialAccount`, `OAuthCredential`, `PublishingJob`, `PublishingResult`) with encrypted refresh tokens at rest (e.g., Fernet/AES-GCM via `ENCRYPTION_KEY`), session/JWT auth boundaries, and per-user storage paths.

### Environment Variables
- **AI & Transcription**: `TRANSCRIPTION_PROVIDER` (`assemblyai` | `whisper` | `youtube_captions`), `ASSEMBLY_AI_API_KEY`, `WHISPER_MODEL_SIZE`, `LLM`, `LLM_FALLBACKS`, `OPENAI_API_KEY` / `OPENROUTER_API_KEY` / `ANTHROPIC_API_KEY` / `GOOGLE_API_KEY` / `GROQ_API_KEY` / `OLLAMA_BASE_URL`.
- **YouTube**: `YOUTUBE_OAUTH_CLIENT_ID`, `YOUTUBE_OAUTH_CLIENT_SECRET`, `YOUTUBE_PROXY_URL`.
- **Instagram**: `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `PUBLIC_MEDIA_BASE_URL` (Instagram Graph API requires a publicly fetchable `video_url`).
- **X / Twitter**: `X_API_KEY`, `X_API_SECRET` (OAuth 1.0a for v1.1/v2 media upload) and/or `X_CLIENT_ID`, `X_CLIENT_SECRET` (OAuth 2.0 PKCE).
- **Security & App**: `DATABASE_URL`, `ENCRYPTION_KEY`, `JWT_SECRET`, `FRONTEND_URL`, `BACKEND_URL`.

---

## 5. Reuse Analysis & Identified Gaps

### Code That Can Be Reused (from `supoclip/backend/src/`)
- `config.py` (trimmed to needed settings), `ai.py`, `clip_duration.py`, `youtube_metadata.py`, `youtube_utils.py`, `stream_source.py`.
- `media/` (`transcription.py`, `reframing.py`, `face_detection.py` + `models/face_detection_yunet_2023mar.onnx`, `captions.py`, `ffmpeg.py`, `source_limits.py`, `talking_head_layout.py`, `interview_layout.py`, `gaming_layout.py`, `reaction_layout.py`, `speaker_framing.py`).
- `social/` (`base.py`, `youtube.py`, `instagram.py`) — extended for multi-channel YouTube selection and database-backed encrypted token storage.

### Code That Should NOT Be Reused
- SupoClip's Stripe billing (`billing.py`, `billing_service.py`), teams/invitations, MCP server, Better Auth Next.js Prisma coupling, heavy `edit_fx`/`broll_overlay` unless requested.
- Postiz's NestJS/Temporal/Prisma monolith (and **any AGPL-3.0 source code** — see Section 6).

### Missing Functionality / Gaps to Build
1. **Live Stream URL Support**: Currently explicitly blocked in `local_clips_app.py` (L426) and `tasks.py`/`stream_source.py`. Needs live stream capture (e.g., `yt-dlp` / `ffmpeg` HLS/DASH bounded capture or completed live VOD handling).
2. **Large Video Support**: Current `local_clips_app.py` buffers uploads in a single form request and has strict caps (`MAX_VIDEO_DURATION`, `YOUTUBE_DOWNLOAD_MAX_BYTES`). Needs chunked/resumable file upload, streaming/disk-backed handling, and long-video chunked transcription/windowing.
3. **Multi-Account & Multi-Channel YouTube**: `local_clips_app.py` stores a single `youtube_tokens.json` and `YouTubeProvider.fetch_profile()` only reads `items[0]`. Must list all channels returned by `channels?part=snippet&mine=true`, allow connecting multiple Google accounts, and let users pick destination channels per publish job.
4. **X / Twitter Integration**: Not present in SupoClip. Needs a clean Python `XProvider` implementing OAuth + chunked media upload (`INIT` → `APPEND` → `FINALIZE` → `STATUS`) + `POST /2/tweets`.
5. **Independent Multi-Platform Publishing Engine**: Job queue (`PENDING`, `PROCESSING`, `UPLOADING`, `PUBLISHED`, `FAILED`, `CANCELLED`), exponential backoff retries, duplicate submission protection, and independent per-destination `PublishingResult` tracking.
6. **SaaS-Ready Multi-User Auth & Encrypted Credentials**: `User`, `Project`, `SocialAccount`, `OAuthCredential` (encrypted at rest), user-isolated storage paths.
7. **Modern Dark-Black Creator Studio UI**: Multi-page frontend (Dashboard, Create Clips, Clip Library, Publishing Studio, Connected Accounts, Publishing History, Settings).

---

## 6. Licensing & Commercial Reuse Considerations

- **SupoClip (`supoclip/LICENSE`)**: **SupoClip Noncommercial Source License Version 1.1** (Shiori LLC).
  - Permits personal/noncommercial use and individual creators self-hosting for their own channels.
  - **Prohibits** commercial/agency use and **operating SupoClip (or a derivative) as a hosted commercial SaaS** without prior express written permission from Shiori LLC (`support@supoclip.com`).
  - Requires preserving license notices and attribution (`Based on SupoClip`) in docs and UI About/Credits.
- **Postiz (`postiz-app/LICENSE`)**: **GNU AGPL-3.0**.
  - Any software incorporating or derived from Postiz code that is run over a network must release its entire source code under AGPL-3.0 (unless a commercial license is obtained from GitroomHQ).
  - **Recommendation**: Do **not** copy Postiz source code into `clipping/`. Write clean-room Python adapters (e.g., for X/Twitter) using official platform APIs so `clipping/` is not encumbered by AGPL-3.0.

