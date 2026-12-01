"""Interactive Clip Editor API routes: audio assets, custom uploads, and FFmpeg rendering."""
from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...config import get_settings
from ...database import get_db
from ...models import Clip, User
from ...security import get_current_user
from ...video.editor_render import (
    FILTER_PRESETS,
    FONTS_DIR,
    EditorRenderOptions,
    SfxCue,
    SubtitleStyleOptions,
    render_edited_clip,
)
from ...video.live_and_large import probe_video_info
from ...workers.clip_worker import _make_thumbnail

router = APIRouter(prefix="/api/editor", tags=["editor"])

ALLOWED_AUDIO_SUFFIXES = {".mp3", ".wav", ".ogg", ".m4a", ".aac"}


class SfxCueIn(BaseModel):
    kind: str = "sfx"
    source: str = "bundled"  # bundled | user
    filename: str
    time_seconds: float = Field(ge=0.0)
    volume: float = Field(default=0.85, ge=0.0, le=2.0)


class SubtitleIn(BaseModel):
    enabled: bool = False
    text: str = ""
    text_color: str = "#FFFFFF"
    highlight_color: str = "#FACC15"
    outline_color: str = "#000000"
    font_name: str = "Inter"
    font_size: int = Field(default=54, ge=24, le=120)
    position: str = "bottom"
    animation: str = "pop"


class EditorRenderRequest(BaseModel):
    title: Optional[str] = None
    preset: str = "original"
    brightness: float = Field(default=0.0, ge=-0.5, le=0.5)
    contrast: float = Field(default=1.0, ge=0.5, le=2.0)
    saturation: float = Field(default=1.0, ge=0.0, le=2.5)
    vignette: bool = False
    sharpness: float = Field(default=0.0, ge=0.0, le=1.5)
    warmth: float = Field(default=0.0, ge=-0.3, le=0.3)
    voice_volume: float = Field(default=1.0, ge=0.0, le=2.0)
    bgm_source: Optional[str] = None  # bundled | user
    bgm_filename: Optional[str] = None
    bgm_volume: float = Field(default=0.22, ge=0.0, le=1.0)
    sfx_cues: List[SfxCueIn] = Field(default_factory=list)
    subtitles: SubtitleIn = Field(default_factory=SubtitleIn)


def _bundled_fx_dir() -> Path:
    return get_settings().resolved_storage_dir / "fx_library"


def _user_fx_dir(user_id: str) -> Path:
    root = get_settings().user_storage_dir(user_id) / "fx"
    (root / "sfx").mkdir(parents=True, exist_ok=True)
    (root / "music").mkdir(parents=True, exist_ok=True)
    return root


def _resolve_audio_path(user_id: str, kind: str, source: str, filename: str) -> Path:
    if kind not in {"sfx", "music"}:
        raise HTTPException(status_code=400, detail="Invalid audio kind")
    safe_name = Path(filename).name
    base = _bundled_fx_dir() / kind if source == "bundled" else _user_fx_dir(user_id) / kind
    target = (base / safe_name).resolve()
    if not target.is_file() or base.resolve() not in target.parents:
        raise HTTPException(status_code=404, detail=f"Audio asset not found: {safe_name}")
    return target


def _list_audio_items(folder: Path, kind: str, source: str) -> list[dict]:
    if not folder.is_dir():
        return []
    items = []
    for p in sorted(folder.iterdir()):
        if p.is_file() and p.suffix.lower() in ALLOWED_AUDIO_SUFFIXES:
            stem = p.stem
            category = stem.split("-", 1)[0] if "-" in stem else "custom"
            label = stem.replace("-", " ").replace("_", " ").title()
            items.append(
                {
                    "filename": p.name,
                    "label": label,
                    "category": category,
                    "kind": kind,
                    "source": source,
                    "url": f"/api/editor/assets/{kind}/{source}/{p.name}",
                }
            )
    return items


@router.get("/assets")
async def list_editor_assets(current_user: User = Depends(get_current_user)):
    bundled = _bundled_fx_dir()
    user_fx = _user_fx_dir(current_user.id)
    fonts = sorted(p.stem.split("-")[0] for p in FONTS_DIR.glob("*.ttf")) if FONTS_DIR.is_dir() else ["Inter"]

    return {
        "presets": FILTER_PRESETS,
        "fonts": list(dict.fromkeys(fonts)),
        "sfx": _list_audio_items(bundled / "sfx", "sfx", "bundled")
        + _list_audio_items(user_fx / "sfx", "sfx", "user"),
        "music": _list_audio_items(bundled / "music", "music", "bundled")
        + _list_audio_items(user_fx / "music", "music", "user"),
    }


@router.get("/assets/{kind}/{source}/{filename}")
async def stream_audio_asset(
    kind: str,
    source: str,
    filename: str,
    current_user: User = Depends(get_current_user),
):
    path = _resolve_audio_path(current_user.id, kind, source, filename)
    media_type = "audio/mpeg" if path.suffix.lower() == ".mp3" else "audio/wav"
    return FileResponse(path, media_type=media_type)


@router.post("/assets/upload")
async def upload_custom_audio(
    kind: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    if kind not in {"sfx", "music"}:
        raise HTTPException(status_code=400, detail="kind must be 'sfx' or 'music'")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_AUDIO_SUFFIXES:
        raise HTTPException(status_code=400, detail=f"Unsupported audio format: {suffix}")
    dest_dir = _user_fx_dir(current_user.id) / kind
    safe_stem = Path(file.filename or "audio").stem[:50].replace(" ", "_")
    dest = dest_dir / f"{safe_stem}_{uuid.uuid4().hex[:6]}{suffix}"
    with dest.open("wb") as out:
        await asyncio.to_thread(shutil.copyfileobj, file.file, out)
    return {
        "filename": dest.name,
        "label": safe_stem.replace("_", " ").title(),
        "category": "custom",
        "kind": kind,
        "source": "user",
        "url": f"/api/editor/assets/{kind}/user/{dest.name}",
    }


@router.post("/render/{clip_id}")
async def render_clip_edits(
    clip_id: str,
    payload: EditorRenderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    clip = (
        await db.execute(
            select(Clip).where(Clip.id == clip_id, Clip.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not clip or not Path(clip.file_path).is_file():
        raise HTTPException(status_code=404, detail="Clip not found")

    bgm_path: Optional[Path] = None
    if payload.bgm_filename:
        bgm_path = _resolve_audio_path(
            current_user.id, "music", payload.bgm_source or "bundled", payload.bgm_filename
        )

    sfx_cues: list[SfxCue] = []
    for cue in payload.sfx_cues:
        p = _resolve_audio_path(current_user.id, "sfx", cue.source, cue.filename)
        sfx_cues.append(SfxCue(path=p, time_seconds=cue.time_seconds, volume=cue.volume))

    user_dir = get_settings().user_storage_dir(current_user.id)
    out_dir = user_dir / "clips" / clip.project_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"{Path(clip.filename).stem}_edit_{uuid.uuid4().hex[:6]}.mp4"
    out_path = out_dir / out_name

    duration = clip.duration_seconds
    if duration <= 0:
        duration = probe_video_info(Path(clip.file_path)).duration_seconds or 15.0

    sub_text = payload.subtitles.text.strip() or clip.transcript_text or ""
    opts = EditorRenderOptions(
        preset=payload.preset,
        brightness=payload.brightness,
        contrast=payload.contrast,
        saturation=payload.saturation,
        vignette=payload.vignette,
        sharpness=payload.sharpness,
        warmth=payload.warmth,
        voice_volume=payload.voice_volume,
        bgm_path=bgm_path,
        bgm_volume=payload.bgm_volume,
        sfx_cues=sfx_cues,
        subtitles=SubtitleStyleOptions(
            enabled=payload.subtitles.enabled,
            text=sub_text,
            text_color=payload.subtitles.text_color,
            highlight_color=payload.subtitles.highlight_color,
            outline_color=payload.subtitles.outline_color,
            font_name=payload.subtitles.font_name,
            font_size=payload.subtitles.font_size,
            position=payload.subtitles.position,
            animation=payload.subtitles.animation,
        ),
    )

    try:
        await asyncio.to_thread(render_edited_clip, Path(clip.file_path), out_path, duration, opts)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    thumbs_dir = user_dir / "thumbnails" / clip.project_id
    thumb_path = await _make_thumbnail(out_path, thumbs_dir)
    new_title = (payload.title or f"{clip.title} (Edited)").strip()[:255]

    edited_clip = Clip(
        user_id=current_user.id,
        project_id=clip.project_id,
        title=new_title,
        description=clip.description,
        hashtags=list(clip.hashtags or []),
        filename=out_name,
        file_path=str(out_path),
        thumbnail_path=str(thumb_path) if thumb_path else None,
        duration_seconds=duration,
        start_time=clip.start_time,
        end_time=clip.end_time,
        aspect_ratio=clip.aspect_ratio,
        virality_score=clip.virality_score,
        hook_title=clip.hook_title,
        transcript_text=sub_text,
        reasoning=clip.reasoning,
    )
    db.add(edited_clip)
    await db.commit()
    await db.refresh(edited_clip)

    return {
        "id": edited_clip.id,
        "title": edited_clip.title,
        "filename": edited_clip.filename,
        "duration_seconds": edited_clip.duration_seconds,
    }

