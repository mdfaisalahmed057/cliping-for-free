"""Background async worker for video download, live stream capture, AI moment detection & clip rendering."""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

from sqlalchemy import select

from ..config import get_settings
from ..database import async_session_factory
from ..models import Clip, Project, SourceVideo
from ..video.live_and_large import (
    capture_live_stream,
    inspect_url_source,
    probe_video_info,
)
from ..video.local_clips import (
    download_source,
    get_transcript,
    render_clips,
    resolve_max_seconds,
    select_segments,
    validate_local_config,
)
from ..video.youtube_metadata import generate_youtube_metadata

logger = logging.getLogger(__name__)


async def _make_thumbnail(clip_path: Path, thumb_dir: Path) -> Optional[Path]:
    import subprocess

    thumb_dir.mkdir(parents=True, exist_ok=True)
    output = thumb_dir / f"{clip_path.stem}.jpg"
    res = await asyncio.to_thread(
        subprocess.run,
        [
            "ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", str(clip_path),
            "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "3", str(output),
        ],
        capture_output=True,
        check=False,
    )
    if res.returncode == 0 and output.is_file() and output.stat().st_size <= 2_000_000:
        return output
    return None


async def _update_project(
    project_id: str,
    *,
    status: Optional[str] = None,
    progress_message: Optional[str] = None,
    progress_pct: Optional[int] = None,
    summary: Optional[str] = None,
    key_topics: Optional[list] = None,
    error_message: Optional[str] = None,
) -> None:
    async with async_session_factory() as db:
        proj = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
        if not proj:
            return
        if status is not None:
            proj.status = status
        if progress_message is not None:
            proj.progress_message = progress_message
        if progress_pct is not None:
            proj.progress_pct = progress_pct
        if summary is not None:
            proj.summary = summary
        if key_topics is not None:
            proj.key_topics = key_topics
        if error_message is not None:
            proj.error_message = error_message
        await db.commit()


async def run_clip_project(project_id: str) -> None:
    """Execute the full clipping pipeline for a Project."""
    settings = get_settings()
    async with async_session_factory() as db:
        proj = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
        src = (await db.execute(select(SourceVideo).where(SourceVideo.project_id == project_id))).scalar_one_or_none()
        if not proj or not src:
            return
        user_id = proj.user_id
        options = dict(proj.options or {})
        source_type = src.source_type
        source_url = src.source_url
        local_file = Path(src.file_path) if src.file_path else None

    user_dir = settings.user_storage_dir(user_id)
    uploads_dir = user_dir / "uploads"
    clips_dir = user_dir / "clips" / project_id
    thumbs_dir = user_dir / "thumbnails" / project_id

    try:
        await _update_project(project_id, status="PROCESSING", progress_message="Validating configuration", progress_pct=5)
        reuse_transcript = bool(options.get("reuse_transcript", False))
        validate_local_config(needs_transcription=not reuse_transcript, needs_llm=True)

        video_path: Optional[Path] = local_file
        if video_path is None:
            if not source_url:
                raise RuntimeError("No source video file or URL provided")
            if source_type == "live_stream":
                await _update_project(project_id, progress_message="Inspecting live stream URL", progress_pct=10)
                info = await inspect_url_source(source_url)
                if info.get("is_live"):
                    capture_secs = int(options.get("live_capture_seconds") or 300)
                    from_start = bool(options.get("live_from_start", False))
                    await _update_project(
                        project_id,
                        progress_message=f"Capturing live stream ({capture_secs}s max)",
                        progress_pct=15,
                    )
                    video_path = await capture_live_stream(
                        source_url,
                        uploads_dir,
                        capture_seconds=capture_secs,
                        from_start=from_start,
                    )
                else:
                    await _update_project(project_id, progress_message="Downloading completed stream VOD", progress_pct=15)
                    video_path = await download_source(source_url, options.get("quality"))
            else:
                await _update_project(project_id, progress_message="Downloading source video", progress_pct=15)
                video_path = await download_source(source_url, options.get("quality"))

        probe = await asyncio.to_thread(probe_video_info, video_path)
        async with async_session_factory() as db:
            src_row = (await db.execute(select(SourceVideo).where(SourceVideo.project_id == project_id))).scalar_one_or_none()
            if src_row:
                src_row.file_path = str(video_path)
                src_row.file_size_bytes = probe.file_size_bytes
                src_row.duration_seconds = probe.duration_seconds
                await db.commit()

        await _update_project(project_id, progress_message="Extracting audio & transcribing", progress_pct=30)
        transcript = await asyncio.to_thread(
            get_transcript, video_path, reuse_transcript=reuse_transcript
        )

        await _update_project(project_id, progress_message="Identifying viral moments with AI", progress_pct=50)
        clip_length = str(options.get("clip_length") or "auto")
        instructions = options.get("instructions") or None
        summary, key_topics, segments = await select_segments(
            transcript, clip_length=clip_length, instructions=instructions
        )
        max_clips = int(options.get("max_clips") or 5)
        segments = segments[:max_clips]
        if not segments:
            raise RuntimeError("AI did not find any suitable clip segments")

        max_seconds = resolve_max_seconds(
            clip_length,
            float(options["max_seconds"]) if options.get("max_seconds") else None,
        )
        output_format = str(options.get("output_format") or "vertical")
        caption_template = str(options.get("caption_template") or "default")
        add_subtitles = bool(options.get("add_subtitles", True))

        loop = asyncio.get_running_loop()

        def on_progress(msg: str) -> None:
            asyncio.run_coroutine_threadsafe(
                _update_project(project_id, progress_message=msg, progress_pct=70),
                loop,
            )

        await _update_project(project_id, progress_message=f"Rendering {len(segments)} clip(s)", progress_pct=65)
        rendered = await render_clips(
            video_path,
            segments,
            clips_dir,
            max_seconds,
            caption_template=caption_template,
            output_format=output_format,
            add_subtitles=add_subtitles,
            on_progress=on_progress,
        )
        if not rendered:
            raise RuntimeError("No clips could be rendered")

        await _update_project(project_id, progress_message="Generating metadata & thumbnails", progress_pct=88)
        async with async_session_factory() as db:
            for item in rendered:
                clip_path = Path(item["path"])
                meta = await generate_youtube_metadata(item, summary=summary, key_topics=key_topics)
                thumb_path = await _make_thumbnail(clip_path, thumbs_dir)
                clip_row = Clip(
                    user_id=user_id,
                    project_id=project_id,
                    title=meta.title,
                    description=meta.description,
                    hashtags=list(meta.tags),
                    filename=clip_path.name,
                    file_path=str(clip_path),
                    thumbnail_path=str(thumb_path) if thumb_path else None,
                    duration_seconds=round(float(item.get("duration") or 0), 1),
                    start_time=float(item.get("start_time_seconds") or 0),
                    end_time=float(item.get("end_time_seconds") or 0),
                    aspect_ratio=output_format,
                    virality_score=int(item.get("virality_score") or 0),
                    hook_title=str(item.get("hook_title") or ""),
                    transcript_text=str(item.get("text") or ""),
                    reasoning=str(item.get("reasoning") or ""),
                )
                db.add(clip_row)
            await db.commit()

        await _update_project(
            project_id,
            status="DONE",
            progress_message=f"Completed {len(rendered)} clip(s)",
            progress_pct=100,
            summary=summary,
            key_topics=key_topics,
        )
    except Exception as exc:
        logger.exception("Clip project %s failed", project_id)
        await _update_project(
            project_id,
            status="FAILED",
            progress_message="Failed",
            error_message=str(exc),
        )

