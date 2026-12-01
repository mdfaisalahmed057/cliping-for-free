import asyncio
import json
import logging
from pathlib import Path
from typing import Any, Callable

from .ai import get_most_relevant_parts_by_transcript
from .clip_duration import clip_duration
from .config import get_config
from .media.transcription import (
    format_ms_to_timestamp,
    get_video_transcript,
    load_cached_transcript_data,
)
from .services.video_service import VideoService
from .youtube_utils import download_youtube_video

logger = logging.getLogger("local_clips")
OUTPUT_FORMATS = (
    "vertical",
    "vertical_fit",
    "vertical_pan",
    "vertical_split",
    "original",
)


def validate_local_config(*, needs_transcription: bool, needs_llm: bool) -> None:
    config = get_config()
    if needs_transcription and config.transcription_provider == "youtube_captions":
        raise RuntimeError("youtube_captions needs a URL; use a prepared transcript or segments")
    if (
        needs_transcription
        and config.transcription_provider == "assemblyai"
        and not config.assembly_ai_api_key
    ):
        raise RuntimeError("ASSEMBLY_AI_API_KEY is missing from .env")
    if needs_llm and not config.llm:
        raise RuntimeError("No LLM configured in .env; set LLM and its provider key")


def transcript_from_cache(video: Path) -> str:
    data = load_cached_transcript_data(video)
    if not data:
        raise RuntimeError(
            f"No transcript cache found for {video}; run once without reuse first"
        )
    lines = []
    for utterance in data.get("utterances") or []:
        start = int(utterance.get("start") or 0)
        end = int(utterance.get("end") or 0)
        speaker = utterance.get("speaker")
        prefix = f"Speaker {speaker}: " if speaker else ""
        text = str(utterance.get("text") or "").strip()
        if text:
            lines.append(
                f"[{format_ms_to_timestamp(start)} - {format_ms_to_timestamp(end)}] {prefix}{text}"
            )
    if not lines:
        words = data.get("words") or []
        if words:
            start = int(words[0].get("start") or 0)
            end = int(words[-1].get("end") or 0)
            text = " ".join(str(word.get("text") or "") for word in words).strip()
            lines.append(
                f"[{format_ms_to_timestamp(start)} - {format_ms_to_timestamp(end)}] {text}"
            )
    if not lines:
        raise RuntimeError(f"Transcript cache for {video} has no words or utterances")
    return "\n".join(lines)


def get_transcript(
    video: Path,
    *,
    transcript_file: Path | None = None,
    reuse_transcript: bool = False,
) -> str:
    if transcript_file is not None:
        return transcript_file.read_text(encoding="utf-8")
    if reuse_transcript:
        return transcript_from_cache(video)
    return get_video_transcript(video)


async def download_source(url: str, quality: str | None = None) -> Path:
    path = await asyncio.to_thread(download_youtube_video, url, 3, None, quality)
    if not path:
        raise RuntimeError(f"Could not download video from {url}")
    return Path(path)


def load_prepared_segments(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("segments") or payload.get("most_relevant_segments")
    if not isinstance(payload, list) or not payload:
        raise RuntimeError(f"No segments found in {path}")
    segments = []
    for item in payload:
        if not isinstance(item, dict) or not item.get("start_time") or not item.get("end_time"):
            continue
        segment = dict(item)
        segment.setdefault("text", "")
        segments.append(segment)
    if not segments:
        raise RuntimeError(f"No usable segments found in {path}")
    return segments


async def select_segments(
    transcript: str,
    *,
    clip_length: str = "auto",
    instructions: str | None = None,
) -> tuple[str, list[str], list[dict[str, Any]]]:
    analysis = await get_most_relevant_parts_by_transcript(
        transcript,
        clip_length=clip_length,
        instructions=instructions,
    )
    segments = []
    for segment in analysis.most_relevant_segments:
        payload = segment.model_dump()
        virality = payload.pop("virality", None) or {}
        payload["virality_score"] = virality.get("total_score", 0)
        payload["hook_score"] = virality.get("hook_score", 0)
        payload["engagement_score"] = virality.get("engagement_score", 0)
        payload["value_score"] = virality.get("value_score", 0)
        payload["shareability_score"] = virality.get("shareability_score", 0)
        payload["hook_type"] = virality.get("hook_type")
        segments.append(payload)
    return analysis.summary, list(analysis.key_topics), segments


def _parse_ts(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or "0").strip()
    parts = [float(p) for p in text.split(":") if p.strip()]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] if parts else 0.0


def _fallback_ffmpeg_clip(
    video: Path,
    segment: dict[str, Any],
    clip_index: int,
    output_dir: Path,
    max_seconds: float,
    output_format: str,
) -> dict[str, Any] | None:
    """Reliable FFmpeg fallback if advanced reframing/FX fails."""
    import subprocess

    start = max(0.0, _parse_ts(segment.get("start_time")))
    end = _parse_ts(segment.get("end_time"))
    duration = min(max_seconds, max(1.0, end - start))
    out_path = output_dir / f"clip_{clip_index + 1}.mp4"
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black"
        if output_format != "original"
        else "scale='min(1920,iw)':'min(1080,ih)':force_original_aspect_ratio=decrease"
    )
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{start:.3f}", "-i", str(video), "-t", f"{duration:.3f}",
        "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
        "-c:a", "aac", "-movflags", "+faststart", str(out_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not out_path.is_file() or out_path.stat().st_size == 0:
        logger.error("Fallback FFmpeg clip %d failed: %s", clip_index + 1, res.stderr[:200])
        return None
    return {
        "path": str(out_path),
        "duration": duration,
        "start_time_seconds": start,
        "end_time_seconds": start + duration,
        "text": segment.get("text") or "",
        "hook_title": segment.get("hook_title") or "",
        "reasoning": segment.get("reasoning") or "",
        "virality_score": segment.get("virality_score") or 0,
    }


async def render_clips(
    video: Path,
    segments: list[dict[str, Any]],
    output_dir: Path,
    max_seconds: float,
    *,
    caption_template: str = "default",
    output_format: str = "vertical",
    add_subtitles: bool = True,
    on_progress: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    for index, segment in enumerate(segments):
        if on_progress:
            on_progress(f"Rendering clip {index + 1}/{len(segments)}")
        info = None
        try:
            info = await VideoService.create_single_clip(
                video_path=video,
                segment=segment,
                clip_index=index,
                output_dir=output_dir,
                caption_template=caption_template,
                output_format=output_format,
                add_subtitles=add_subtitles,
                max_clip_seconds=max_seconds,
            )
        except Exception as exc:
            logger.warning("Primary render failed for clip %d (%s); using FFmpeg fallback", index + 1, exc)
        if info is None:
            logger.warning("Clip %d primary render returned None; trying FFmpeg fallback", index + 1)
            info = await asyncio.to_thread(
                _fallback_ffmpeg_clip,
                video,
                segment,
                index,
                output_dir,
                max_seconds,
                output_format,
            )
        if info is None:
            logger.warning("Clip %d could not be rendered", index + 1)
        else:
            clips.append(info)
    return clips


def resolve_max_seconds(clip_length: str, override: float | None) -> float:
    return override or clip_duration(clip_length).maximum
