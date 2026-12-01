# Architecture Overview

## System Design

`clipping/` is a standalone, SaaS-ready AI video clipping and multi-platform social publishing application with completely decoupled frontend and backend services.

```
+---------------------------+          REST / JSON + Chunked Upload          +----------------------------------+
|   Next.js 15+ Frontend    |  <------------------------------------------>  |        FastAPI Backend           |
|   (App Router, Tailwind)  |          JWT Bearer Auth + File Streams        |   (SQLAlchemy Async + Workers)   |
+---------------------------+                                                +----------------------------------+
                                                                               |              |               |
                                                                               v              v               v
                                                                       [Video Pipeline] [PublishingMgr] [SQLite / PG]
                                                                        - yt-dlp/ffmpeg  - YouTube v3
                                                                        - Live capture   - Instagram v26
                                                                        - AssemblyAI     - X API v2
                                                                        - PydanticAI     - Exponential
                                                                        - YuNet 9:16       backoff
```

## Multi-Tenant / SaaS-Ready Boundaries
- Every `Project`, `SourceVideo`, `Clip`, `SocialAccount`, `OAuthCredential`, `PublishingJob`, and `PublishingResult` is scoped by `user_id`.
- Storage is isolated on disk under `storage/users/<user_id>/{uploads,chunks,clips,thumbnails,cache}`.
- OAuth refresh tokens and access tokens are encrypted at rest with Fernet (`ENCRYPTION_KEY`) and never returned to the frontend.
- SQLite (`sqlite+aiosqlite`) is used by default for zero-setup local execution; switching `DATABASE_URL` to `postgresql+asyncpg://...` enables PostgreSQL without code changes.

## Video & Live Stream Pipeline
1. **Source Ingestion**:
   - **Chunked Big-Video Upload**: Browser slices multi-GB files into 10 MB chunks (`POST /api/uploads/init` → `/chunk` → `/complete`) and streams them directly to disk with zero OOM.
   - **Video URL**: Downloads via `yt-dlp` (`app/video/youtube_utils.py` / `stream_source.py`).
   - **Live Stream URL**: `inspect_url_source()` detects active live streams vs. ended live VODs. Active streams are captured via `ffmpeg`/`yt-dlp` for a bounded duration (`capture_live_stream`, configurable up to `LIVE_STREAM_MAX_CAPTURE_SECONDS`).
2. **Transcription**: Mono 16kHz audio extraction + AssemblyAI (word-level timestamps), local Whisper, or YouTube captions, cached per source.
3. **AI Moment Detection**: `ai.py` windows long transcripts (>15m into 12m overlapping windows), scores virality (hook, engagement, value, shareability), snaps timestamps, and generates YouTube metadata.
4. **Rendering**: `VideoService.create_single_clip` + `reframing.py` + `YuNetFaceDetector` + `captions.py` render 9:16 vertical (or original) MP4s with burned-in word-level ASS subtitles and hook titles.

## Multi-Account Publishing Engine
- **YouTube**: Google OAuth 2.0 (`offline`, `consent select_account`) retrieves **all** channels via `youtube/v3/channels?part=snippet&mine=true`, stores each channel as an independent `SocialAccount`, and uploads via 8 MB chunked resumable `videos.insert` + optional `thumbnails/set`.
- **Instagram**: Meta Instagram Login v26.0 (Business/Creator accounts), 60-day long-lived token refresh, Reels container creation via `PUBLIC_MEDIA_BASE_URL`.
- **X / Twitter**: OAuth 2.0 PKCE (`media.write`, `tweet.write`, `users.read`, `offline.access`) + chunked `media/upload` (`initialize` → `append` → `finalize` → `STATUS`) + `POST /2/tweets`.
- **Resilience**: Each destination creates an independent `PublishingResult`. Failures on one platform never cancel other destinations. Retryable errors use exponential backoff (`30s * 2^attempt`).

