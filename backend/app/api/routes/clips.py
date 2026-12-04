"""Clip library routes: list, inspect, stream/download, update metadata, delete, AI regenerate."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...models import Clip, Project, User
from ...schemas import ClipUpdateRequest
from ...security import get_current_user
from ...video.youtube_metadata import generate_youtube_metadata

router = APIRouter(prefix="/api/clips", tags=["clips"])


def _serialize_clip(c: Clip) -> dict:
    return {
        "id": c.id,
        "project_id": c.project_id,
        "title": c.title,
        "description": c.description,
        "hashtags": c.hashtags,
        "filename": c.filename,
        "duration_seconds": c.duration_seconds,
        "start_time": c.start_time,
        "end_time": c.end_time,
        "aspect_ratio": c.aspect_ratio,
        "virality_score": c.virality_score,
        "hook_title": c.hook_title,
        "reasoning": c.reasoning,
        "transcript_text": c.transcript_text,
        "has_thumbnail": bool(c.thumbnail_path and Path(c.thumbnail_path).is_file()),
        "created_at": c.created_at.isoformat(),
    }


@router.get("")
async def list_clips(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Clip)
        .where(Clip.user_id == current_user.id)
        .order_by(Clip.created_at.desc())
        .limit(200)
    )
    return {"clips": [_serialize_clip(c) for c in res.scalars().all()]}


@router.get("/{clip_id}")
async def get_clip(
    clip_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    c = (
        await db.execute(
            select(Clip).where(Clip.id == clip_id, Clip.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Clip not found")
    return _serialize_clip(c)


@router.patch("/{clip_id}")
async def update_clip(
    clip_id: str,
    payload: ClipUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    c = (
        await db.execute(
            select(Clip).where(Clip.id == clip_id, Clip.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Clip not found")
    if payload.title is not None:
        c.title = payload.title.strip()
    if payload.description is not None:
        c.description = payload.description
    if payload.hashtags is not None:
        c.hashtags = [t.strip().lstrip("#") for t in payload.hashtags if t.strip()]
    await db.commit()
    await db.refresh(c)
    return _serialize_clip(c)


@router.delete("/{clip_id}")
async def delete_clip(
    clip_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    c = (
        await db.execute(
            select(Clip).where(Clip.id == clip_id, Clip.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Clip not found")
    for p_str in (c.file_path, c.thumbnail_path):
        if p_str:
            p = Path(p_str)
            if p.is_file():
                p.unlink(missing_ok=True)
    await db.delete(c)
    await db.commit()
    return {"deleted": True}


@router.get("/{clip_id}/file")
async def stream_clip_file(
    clip_id: str,
    download: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    c = (
        await db.execute(
            select(Clip).where(Clip.id == clip_id, Clip.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not c or not Path(c.file_path).is_file():
        raise HTTPException(status_code=404, detail="Clip file not found")
    headers = {"Content-Disposition": f'attachment; filename="{c.filename}"'} if download else None
    return FileResponse(c.file_path, media_type="video/mp4", headers=headers)


@router.get("/{clip_id}/thumbnail")
async def get_clip_thumbnail(
    clip_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    c = (
        await db.execute(
            select(Clip).where(Clip.id == clip_id, Clip.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not c or not c.thumbnail_path or not Path(c.thumbnail_path).is_file():
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    return FileResponse(c.thumbnail_path, media_type="image/jpeg")


@router.post("/{clip_id}/regenerate-metadata")
async def regenerate_metadata(
    clip_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    c = (
        await db.execute(
            select(Clip).where(Clip.id == clip_id, Clip.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Clip not found")
    proj = (
        await db.execute(select(Project).where(Project.id == c.project_id))
    ).scalar_one_or_none()
    meta = await generate_youtube_metadata(
        {
            "text": c.transcript_text,
            "hook_title": c.hook_title,
            "reasoning": c.reasoning,
        },
        summary=proj.summary if proj else "",
        key_topics=list(proj.key_topics or []) if proj else [],
    )
    c.title = meta.title
    c.description = meta.description
    c.hashtags = list(meta.tags)
    await db.commit()
    await db.refresh(c)
    return _serialize_clip(c)

