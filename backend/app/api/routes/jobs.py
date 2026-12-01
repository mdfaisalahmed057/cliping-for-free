"""Clip generation job/project routes (URL, live stream URL, or uploaded big video)."""
from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.datastructures import UploadFile

from ...config import get_settings
from ...database import get_db
from ...models import Project, SourceVideo, User
from ...security import get_current_user
from ...video.live_and_large import ALLOWED_VIDEO_SUFFIXES
from ...video.local_clips import OUTPUT_FORMATS
from ...workers.clip_worker import run_clip_project

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _serialize_project(p: Project) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "status": p.status,
        "progress_message": p.progress_message,
        "progress_pct": p.progress_pct,
        "summary": p.summary,
        "key_topics": p.key_topics,
        "options": p.options,
        "error_message": p.error_message,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
        "source": (
            {
                "source_type": p.source_video.source_type,
                "source_url": p.source_video.source_url,
                "original_filename": p.source_video.original_filename,
                "duration_seconds": p.source_video.duration_seconds,
                "file_size_bytes": p.source_video.file_size_bytes,
                "is_live_capture": p.source_video.is_live_capture,
            }
            if p.source_video
            else None
        ),
        "clips": [
            {
                "id": c.id,
                "title": c.title,
                "description": c.description,
                "hashtags": c.hashtags,
                "filename": c.filename,
                "duration_seconds": c.duration_seconds,
                "aspect_ratio": c.aspect_ratio,
                "virality_score": c.virality_score,
                "hook_title": c.hook_title,
                "has_thumbnail": bool(c.thumbnail_path),
                "created_at": c.created_at.isoformat(),
            }
            for c in (p.clips or [])
        ],
    }


@router.get("")
async def list_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Project)
        .options(selectinload(Project.source_video), selectinload(Project.clips))
        .where(Project.user_id == current_user.id)
        .order_by(Project.created_at.desc())
        .limit(50)
    )
    return {"projects": [_serialize_project(p) for p in res.scalars().all()]}


@router.post("")
async def create_job(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    user_dir = settings.user_storage_dir(current_user.id)
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        payload = await request.json()
        upload_file: Optional[UploadFile] = None
    else:
        form = await request.form()
        payload = {k: v for k, v in form.items() if isinstance(v, str)}
        candidate = form.get("file")
        upload_file = candidate if isinstance(candidate, UploadFile) and candidate.filename else None

    source_mode = str(payload.get("source_mode") or "file").strip().lower()
    if source_mode not in {"file", "url", "live_stream"}:
        raise HTTPException(status_code=400, detail="source_mode must be file, url, or live_stream")

    source_url: Optional[str] = None
    local_path: Optional[Path] = None
    original_filename: Optional[str] = None
    title = str(payload.get("title") or "").strip()

    if source_mode == "file":
        uploaded_path_str = str(payload.get("uploaded_file_path") or "").strip()
        if uploaded_path_str:
            candidate_path = Path(uploaded_path_str).resolve()
            if not candidate_path.is_file() or user_dir.resolve() not in candidate_path.parents:
                raise HTTPException(status_code=404, detail="Uploaded video file not found")
            local_path = candidate_path
            original_filename = str(payload.get("original_filename") or candidate_path.name)
        elif upload_file:
            suffix = Path(upload_file.filename or "").suffix.lower()
            if suffix not in ALLOWED_VIDEO_SUFFIXES:
                raise HTTPException(status_code=400, detail=f"Unsupported video type: {suffix}")
            local_path = user_dir / "uploads" / f"{uuid.uuid4().hex[:12]}{suffix}"
            with local_path.open("wb") as out:
                await asyncio.to_thread(shutil.copyfileobj, upload_file.file, out, 8 * 1024 * 1024)
            original_filename = upload_file.filename
        else:
            raise HTTPException(status_code=400, detail="Provide a video file or uploaded_file_path")
        if not title:
            title = Path(original_filename or "Uploaded Video").stem
    else:
        source_url = str(payload.get("url") or "").strip()
        parsed = urlparse(source_url)
        if not source_url or parsed.scheme not in {"http", "https", "rtmp", "rtmps"}:
            raise HTTPException(status_code=400, detail="Enter a valid video or live stream URL")
        if not title:
            title = "Live Stream Capture" if source_mode == "live_stream" else "URL Video Project"

    max_clips = max(1, min(20, int(payload.get("max_clips") or 5)))
    clip_length = str(payload.get("clip_length") or "auto")
    if clip_length not in {"auto", "short", "medium", "long"}:
        raise HTTPException(status_code=400, detail="Invalid clip_length")
    output_format = str(payload.get("output_format") or "vertical")
    if output_format not in OUTPUT_FORMATS:
        raise HTTPException(status_code=400, detail="Invalid output_format")

    add_subtitles = str(payload.get("add_subtitles", "true")).lower() not in {"false", "0", "no"}
    reuse_transcript = str(payload.get("reuse_transcript", "false")).lower() in {"true", "1", "yes", "on"}
    live_capture_seconds = int(payload.get("live_capture_seconds") or 300)
    live_from_start = str(payload.get("live_from_start", "false")).lower() in {"true", "1", "yes", "on"}

    options = {
        "max_clips": max_clips,
        "max_seconds": float(payload["max_seconds"]) if payload.get("max_seconds") else None,
        "clip_length": clip_length,
        "output_format": output_format,
        "caption_template": str(payload.get("caption_template") or "default"),
        "add_subtitles": add_subtitles,
        "reuse_transcript": reuse_transcript,
        "instructions": str(payload.get("instructions") or "").strip() or None,
        "quality": str(payload.get("quality") or "").strip() or None,
        "live_capture_seconds": live_capture_seconds,
        "live_from_start": live_from_start,
    }

    project = Project(
        user_id=current_user.id,
        title=title[:255],
        status="PENDING",
        progress_message="Queued for processing",
        progress_pct=0,
        options=options,
    )
    db.add(project)
    await db.flush()

    src = SourceVideo(
        user_id=current_user.id,
        project_id=project.id,
        source_type=source_mode,
        source_url=source_url,
        file_path=str(local_path) if local_path else None,
        original_filename=original_filename,
        file_size_bytes=local_path.stat().st_size if local_path and local_path.is_file() else None,
        is_live_capture=(source_mode == "live_stream"),
    )
    db.add(src)
    await db.commit()

    asyncio.create_task(run_clip_project(project.id))
    return {"project_id": project.id, "status": "PENDING"}


@router.get("/{project_id}")
async def get_job(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Project)
        .options(selectinload(Project.source_video), selectinload(Project.clips))
        .where(Project.id == project_id, Project.user_id == current_user.id)
    )
    project = res.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return _serialize_project(project)

