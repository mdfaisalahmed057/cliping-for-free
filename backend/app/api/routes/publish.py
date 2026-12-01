"""Multi-platform publishing studio & publishing history routes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...config import get_settings
from ...database import get_db
from ...models import Clip, PublishingJob, PublishingResult, User
from ...schemas import (
    BatchPublishCreateRequest,
    PublishCreateRequest,
    PublishingJobOut,
    PublishingResultOut,
)
from ...security import get_current_user
from ...social.manager import PublishingManager

router = APIRouter(tags=["publishing"])


def _serialize_job(job: PublishingJob) -> PublishingJobOut:
    return PublishingJobOut(
        id=job.id,
        clip_id=job.clip_id,
        title=job.title,
        description=job.description,
        hashtags=list(job.hashtags or []),
        privacy_level=job.privacy_level,
        status=job.status,
        scheduled_for=job.scheduled_for,
        created_at=job.created_at,
        results=[
            PublishingResultOut(
                id=r.id,
                social_account_id=r.social_account_id,
                platform=r.platform,
                account_name=r.account_name,
                status=r.status,
                upload_progress=r.upload_progress,
                attempt_count=r.attempt_count,
                external_post_id=r.external_post_id,
                external_url=r.external_url,
                error_message=r.error_message,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
            for r in (job.results or [])
        ],
    )


@router.post("/api/publish", response_model=PublishingJobOut)
async def create_publish_job(
    payload: PublishCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    user_dir = settings.user_storage_dir(current_user.id).resolve()

    media_path: Optional[Path] = None
    thumb_path: Optional[str] = None
    clip_id: Optional[str] = None

    if payload.clip_id:
        clip = (
            await db.execute(
                select(Clip).where(Clip.id == payload.clip_id, Clip.user_id == current_user.id)
            )
        ).scalar_one_or_none()
        if not clip or not Path(clip.file_path).is_file():
            raise HTTPException(status_code=404, detail="Selected clip not found")
        media_path = Path(clip.file_path)
        clip_id = clip.id
        if payload.use_clip_thumbnail and clip.thumbnail_path and Path(clip.thumbnail_path).is_file():
            thumb_path = clip.thumbnail_path
    elif payload.uploaded_file_path:
        candidate = Path(payload.uploaded_file_path).resolve()
        if not candidate.is_file() or user_dir not in candidate.parents:
            raise HTTPException(status_code=404, detail="Uploaded video file not found")
        media_path = candidate
    else:
        raise HTTPException(status_code=400, detail="Select a clip or upload a video file")

    privacy = payload.privacy_level if payload.privacy_level in {"public", "unlisted", "private"} else "private"
    try:
        job = await PublishingManager.create_job(
            db,
            user_id=current_user.id,
            media_file_path=str(media_path),
            title=payload.title.strip(),
            description=payload.description,
            hashtags=[h.strip().lstrip("#") for h in payload.hashtags if h.strip()],
            privacy_level=privacy,
            account_ids=payload.account_ids,
            clip_id=clip_id,
            thumbnail_path=thumb_path,
            scheduled_for=payload.scheduled_for,
            idempotency_key=payload.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _serialize_job(job)


@router.post("/api/publish/batch")
async def create_batch_publish_jobs(
    payload: BatchPublishCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create independent publishing jobs for multiple clips/videos across selected accounts."""
    settings = get_settings()
    user_dir = settings.user_storage_dir(current_user.id).resolve()
    privacy = payload.privacy_level if payload.privacy_level in {"public", "unlisted", "private"} else "private"
    base_time = payload.scheduled_for or datetime.now(timezone.utc)

    items: list[dict] = []
    if payload.clip_ids:
        res = await db.execute(
            select(Clip).where(Clip.id.in_(payload.clip_ids), Clip.user_id == current_user.id)
        )
        by_id = {c.id: c for c in res.scalars().all()}
        for cid in payload.clip_ids:
            c = by_id.get(cid)
            if not c or not Path(c.file_path).is_file():
                raise HTTPException(status_code=404, detail=f"Clip not found: {cid}")
            thumb = (
                c.thumbnail_path
                if payload.use_clip_thumbnail and c.thumbnail_path and Path(c.thumbnail_path).is_file()
                else None
            )
            items.append(
                {
                    "clip_id": c.id,
                    "media_file_path": c.file_path,
                    "thumbnail_path": thumb,
                    "title": (payload.title_override or c.title).strip()[:255],
                    "description": payload.description_override if payload.description_override is not None else c.description,
                    "hashtags": payload.hashtags or list(c.hashtags or []),
                }
            )

    for raw_path in payload.uploaded_file_paths:
        candidate = Path(raw_path).resolve()
        if not candidate.is_file() or user_dir not in candidate.parents:
            raise HTTPException(status_code=404, detail=f"Uploaded file not found: {raw_path}")
        items.append(
            {
                "clip_id": None,
                "media_file_path": str(candidate),
                "thumbnail_path": None,
                "title": (payload.title_override or candidate.stem).strip()[:255],
                "description": payload.description_override or "",
                "hashtags": payload.hashtags,
            }
        )

    if not items:
        raise HTTPException(status_code=400, detail="Select at least one clip or video file")

    created_jobs: list[PublishingJobOut] = []
    for idx, item in enumerate(items):
        sched = (
            base_time + timedelta(minutes=idx * payload.stagger_minutes)
            if (payload.scheduled_for or (payload.stagger_minutes > 0 and idx > 0))
            else None
        )
        try:
            job = await PublishingManager.create_job(
                db,
                user_id=current_user.id,
                media_file_path=item["media_file_path"],
                title=item["title"],
                description=item["description"],
                hashtags=[h.strip().lstrip("#") for h in item["hashtags"] if h.strip()],
                privacy_level=privacy,
                account_ids=payload.account_ids,
                clip_id=item["clip_id"],
                thumbnail_path=item["thumbnail_path"],
                scheduled_for=sched,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        created_jobs.append(_serialize_job(job))

    return {"jobs": created_jobs, "total_jobs": len(created_jobs)}


@router.get("/api/publish/jobs")
async def list_publish_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(PublishingJob)
        .options(selectinload(PublishingJob.results))
        .where(PublishingJob.user_id == current_user.id)
        .order_by(PublishingJob.created_at.desc())
        .limit(100)
    )
    return {"jobs": [_serialize_job(j) for j in res.scalars().all()]}


@router.get("/api/publish/jobs/{job_id}", response_model=PublishingJobOut)
async def get_publish_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(PublishingJob)
        .options(selectinload(PublishingJob.results))
        .where(PublishingJob.id == job_id, PublishingJob.user_id == current_user.id)
    )
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    return _serialize_job(job)


@router.post("/api/publish/results/{result_id}/retry")
async def retry_publish_result(
    result_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(PublishingResult).where(
            PublishingResult.id == result_id, PublishingResult.user_id == current_user.id
        )
    )
    pub_res = res.scalar_one_or_none()
    if not pub_res:
        raise HTTPException(status_code=404, detail="Publishing result not found")
    if pub_res.status == "PUBLISHED":
        raise HTTPException(status_code=400, detail="Destination is already published")
    pub_res.status = "PENDING"
    pub_res.attempt_count = 0
    pub_res.next_retry_at = None
    pub_res.error_message = None
    await db.commit()
    return {"queued": True}


@router.post("/api/publish/jobs/{job_id}/cancel")
async def cancel_publish_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(PublishingJob)
        .options(selectinload(PublishingJob.results))
        .where(PublishingJob.id == job_id, PublishingJob.user_id == current_user.id)
    )
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found")
    job.status = "CANCELLED"
    for r in job.results:
        if r.status in {"PENDING", "FAILED"}:
            r.status = "CANCELLED"
    await db.commit()
    return {"cancelled": True}


@router.get("/api/public/media/{clip_id}/{filename}")
async def serve_public_media_for_instagram(
    clip_id: str,
    filename: str,
    db: AsyncSession = Depends(get_db),
):
    """Publicly fetchable clip endpoint required by Instagram Reels API."""
    clip = (await db.execute(select(Clip).where(Clip.id == clip_id))).scalar_one_or_none()
    if not clip or clip.filename != filename or not Path(clip.file_path).is_file():
        raise HTTPException(status_code=404, detail="Media not found")
    return FileResponse(clip.file_path, media_type="video/mp4")

