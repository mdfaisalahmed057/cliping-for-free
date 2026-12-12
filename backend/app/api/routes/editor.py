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
from ...models import Clip, SourceVideo, User
from ...security import get_current_user
from ...video.editor_render import (
    FILTER_PRESETS,
    FONTS_DIR,
    EditorRenderOptions,
    SfxCue,
    SubtitleStyleOptions,
    VisualCue,
    render_edited_clip,
)
from ...video.live_and_large import probe_video_info
from ...video.motion_fx import STYLE_THEMES
from ...video.pipeline.alignment import align_narration
from ...video.pipeline.qa import evaluate_timeline_and_render
from ...video.pipeline.scene_planner import plan_semantic_scenes
from ...video.pipeline.timeline import build_synchronized_timeline
from ...workers.clip_worker import _make_thumbnail

router = APIRouter(prefix="/api/editor", tags=["editor"])

ALLOWED_AUDIO_SUFFIXES = {".mp3", ".wav", ".ogg", ".m4a", ".aac"}


class SfxCueIn(BaseModel):
    kind: str = "sfx"
    source: str = "bundled"  # bundled | user
    filename: str
    time_seconds: float = Field(ge=0.0)
    volume: float = Field(default=0.85, ge=0.0, le=2.0)


class VisualCueIn(BaseModel):
    filename: str
    start_seconds: float = Field(ge=0.0)
    end_seconds: float = Field(ge=0.1)
    opacity: float = Field(default=0.95, ge=0.1, le=1.0)


class AutoEnhanceRequest(BaseModel):
    style: str = "spiral"
    transcript: Optional[str] = None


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
    visual_cues: List[VisualCueIn] = Field(default_factory=list)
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


@router.get("/assets/generated/{filename}")
async def stream_generated_motion(
    filename: str,
    current_user: User = Depends(get_current_user),
):
    safe_name = Path(filename).name
    gen_dir = (_user_fx_dir(current_user.id) / "generated").resolve()
    target = (gen_dir / safe_name).resolve()
    if not target.is_file() or gen_dir not in target.parents:
        raise HTTPException(status_code=404, detail="Generated motion asset not found")
    media_type = "image/png" if target.suffix.lower() == ".png" else "video/quicktime"
    return FileResponse(target, media_type=media_type)


@router.post("/auto-enhance/{clip_id}")
async def auto_enhance_clip(
    clip_id: str,
    payload: AutoEnhanceRequest,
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

    style_key = payload.style.lower().strip()
    if style_key not in STYLE_THEMES:
        style_key = "spiral"
    theme = STYLE_THEMES[style_key]

    duration = clip.duration_seconds
    if duration <= 0:
        duration = probe_video_info(Path(clip.file_path)).duration_seconds or 15.0

    transcript = (
        (payload.transcript or "").strip()
        or (clip.transcript_text or "").strip()
        or (clip.reasoning or "").strip()
        or (clip.title or "").strip()
    )

    gen_dir = _user_fx_dir(current_user.id) / "generated"
    src_video = (
        await db.execute(
            select(SourceVideo).where(SourceVideo.project_id == clip.project_id)
        )
    ).scalar_one_or_none()
    cache_path = (
        Path(src_video.transcript_cache_path)
        if src_video and src_video.transcript_cache_path
        else None
    )

    aligned = await asyncio.to_thread(
        align_narration,
        Path(clip.file_path),
        transcript,
        duration,
        cache_path,
        clip.start_time,
        clip.end_time,
    )
    plan = await plan_semantic_scenes(aligned, style_key)
    timeline = await asyncio.to_thread(
        build_synchronized_timeline,
        aligned,
        plan,
        style_key,
        gen_dir,
    )
    qa_report = await asyncio.to_thread(
        evaluate_timeline_and_render, timeline, None, gen_dir
    )

    # Match each visual beat to a real SFX file at the exact beat timestamp (-8 dB = 0.40)
    bundled_sfx = _list_audio_items(_bundled_fx_dir() / "sfx", "sfx", "bundled")
    user_sfx = _list_audio_items(_user_fx_dir(current_user.id) / "sfx", "sfx", "user")
    all_sfx = bundled_sfx + user_sfx

    def _pick_sfx(kind_key: str) -> Optional[dict]:
        patterns = {
            "whoosh": ["whoosh", "swoosh", "transition"],
            "boom": ["boom", "impact", "vine"],
            "pop": ["pop", "ui", "shutter"],
            "ding": ["ding", "alert", "bell"],
            "riser": ["riser", "tension"],
            "success": ["success", "chime", "yay"],
        }.get(kind_key, [kind_key])
        for pat in patterns:
            for item in all_sfx:
                if pat in item["filename"].lower() or pat in item["label"].lower():
                    return item
        return all_sfx[0] if all_sfx else None

    synced_sfx = []
    for sc in timeline.scenes:
        matched = _pick_sfx(sc.sfx_kind)
        if matched:
            synced_sfx.append(
                {
                    "id": uuid.uuid4().hex,
                    "filename": matched["filename"],
                    "label": matched["label"],
                    "source": matched["source"],
                    "time_seconds": sc.start_seconds,
                    "volume": 0.40,
                }
            )
        if sc.motion_preset == "search_click":
            click_sfx = _pick_sfx("pop")
            if click_sfx:
                click_t = round(sc.start_seconds + 0.62 * max(1.0, sc.end_seconds - sc.start_seconds), 2)
                synced_sfx.append(
                    {
                        "id": uuid.uuid4().hex,
                        "filename": click_sfx["filename"],
                        "label": click_sfx["label"],
                        "source": click_sfx["source"],
                        "time_seconds": click_t,
                        "volume": 0.40,
                    }
                )

    preset_name = str(theme["filter_preset"])
    preset_values = FILTER_PRESETS.get(preset_name, FILTER_PRESETS["original"])

    return {
        "style": style_key,
        "label": theme["label"],
        "preset": preset_name,
        "preset_values": preset_values,
        "subtitles": {
            "enabled": False,
            "text": aligned.full_text or transcript,
            "text_color": theme["sub_color"],
            "highlight_color": theme["sub_highlight"],
            "font_name": theme["sub_font"],
            "animation": theme["sub_animation"],
        },
        "sfx_cues": synced_sfx,
        "visual_cues": [
            {
                "id": sc.scene_id,
                "kind": sc.motion_preset,
                "label": sc.label,
                "filename": sc.asset_filename,
                "url": f"/api/editor/assets/generated/{sc.asset_filename}",
                "preview_url": f"/api/editor/assets/generated/{sc.preview_filename}",
                "start_seconds": sc.start_seconds,
                "end_seconds": sc.end_seconds,
                "opacity": 0.96,
                "visual_category": sc.visual_category,
                "relevance_score": sc.relevance_score,
            }
            for sc in timeline.scenes
        ],
        "timeline": timeline.to_dict(),
        "qa_report": qa_report.to_dict(),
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

    gen_dir = (_user_fx_dir(current_user.id) / "generated").resolve()
    visual_cues: list[VisualCue] = []
    for vc in payload.visual_cues:
        safe_name = Path(vc.filename).name
        vp = (gen_dir / safe_name).resolve()
        if vp.is_file() and gen_dir in vp.parents:
            visual_cues.append(
                VisualCue(
                    path=vp,
                    start_seconds=vc.start_seconds,
                    end_seconds=vc.end_seconds,
                    opacity=vc.opacity,
                )
            )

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
        visual_cues=visual_cues,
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

