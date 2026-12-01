"""Live stream bounded capture and big-video (chunked upload / long duration) support."""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from ..config import get_settings

logger = logging.getLogger(__name__)

ALLOWED_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".ts", ".flv"}
DIRECT_STREAM_SUFFIXES = (".m3u8", ".mpd")


@dataclass
class VideoProbeInfo:
    duration_seconds: float
    width: int
    height: int
    fps: float
    file_size_bytes: int


def probe_video_info(video_path: Path) -> VideoProbeInfo:
    """Inspect a local video file with ffprobe."""
    size = video_path.stat().st_size if video_path.is_file() else 0
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,r_frame_rate:format=duration",
        "-of",
        "json",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    duration = 0.0
    width = 0
    height = 0
    fps = 30.0
    if res.returncode == 0 and res.stdout:
        try:
            data = json.loads(res.stdout)
            fmt = data.get("format") or {}
            duration = float(fmt.get("duration") or 0.0)
            streams = data.get("streams") or []
            if streams:
                s = streams[0]
                width = int(s.get("width") or 0)
                height = int(s.get("height") or 0)
                rate = str(s.get("r_frame_rate") or "30/1")
                if "/" in rate:
                    num, den = rate.split("/", 1)
                    if float(den) > 0:
                        fps = float(num) / float(den)
                else:
                    fps = float(rate)
        except (ValueError, TypeError, ZeroDivisionError):
            pass
    return VideoProbeInfo(
        duration_seconds=duration,
        width=width,
        height=height,
        fps=fps,
        file_size_bytes=size,
    )


def _is_direct_stream_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme in {"rtmp", "rtmps"}:
        return True
    return parsed.path.lower().endswith(DIRECT_STREAM_SUFFIXES)


async def inspect_url_source(url: str) -> dict:
    """Use yt-dlp --dump-json to check if URL is live, ended live VOD, or standard video."""
    if _is_direct_stream_url(url):
        return {"is_live": True, "title": "Direct Live Stream", "duration": None}

    def _probe() -> dict:
        cmd = ["yt-dlp", "--no-playlist", "--dump-single-json", "--no-warnings", url]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
        if res.returncode != 0 or not res.stdout.strip():
            return {"is_live": "/live/" in urlparse(url).path, "title": "Remote Video", "duration": None}
        try:
            info = json.loads(res.stdout)
            return {
                "is_live": bool(info.get("is_live")) or info.get("live_status") == "is_live",
                "title": info.get("title") or "Remote Video",
                "duration": info.get("duration"),
            }
        except ValueError:
            return {"is_live": False, "title": "Remote Video", "duration": None}

    return await asyncio.to_thread(_probe)


async def capture_live_stream(
    url: str,
    output_dir: Path,
    capture_seconds: int = 300,
    from_start: bool = False,
) -> Path:
    """
    Capture a bounded segment of an active live stream into an MP4 file.
    Works for YouTube Live, Twitch, Kick, and direct HLS/RTMP streams.
    """
    settings = get_settings()
    bounded = max(15, min(int(capture_seconds), settings.live_stream_max_capture_seconds))
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"live_{uuid.uuid4().hex[:10]}.mp4"

    def _run_capture() -> Path:
        if _is_direct_stream_url(url):
            cmd = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                url,
                "-t",
                str(bounded),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(target),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=bounded + 120, check=False)
            if res.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
                raise RuntimeError(f"Live stream capture failed: {res.stderr.strip()[:300]}")
            return target

        # Resolve stream manifest URL via yt-dlp -g, then capture with ffmpeg -t
        ytdlp_cmd = ["yt-dlp", "--no-playlist", "-f", "best[ext=mp4]/best", "-g"]
        if from_start:
            ytdlp_cmd.append("--live-from-start")
        ytdlp_cmd.append(url)

        probe = subprocess.run(ytdlp_cmd, capture_output=True, text=True, timeout=60, check=False)
        stream_urls = [line.strip() for line in (probe.stdout or "").splitlines() if line.strip()]
        if probe.returncode == 0 and stream_urls:
            ffmpeg_cmd = ["ffmpeg", "-y", "-loglevel", "error"]
            for s_url in stream_urls[:2]:
                ffmpeg_cmd.extend(["-i", s_url])
            ffmpeg_cmd.extend([
                "-t",
                str(bounded),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(target),
            ])
            res = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=bounded + 120, check=False)
            if res.returncode == 0 and target.is_file() and target.stat().st_size > 0:
                return target

        # Fallback: yt-dlp --download-sections
        fallback_cmd = [
            "yt-dlp",
            "--no-playlist",
            "--download-sections",
            f"*0-{bounded}",
            "--merge-output-format",
            "mp4",
            "-o",
            str(target),
        ]
        if from_start:
            fallback_cmd.append("--live-from-start")
        fallback_cmd.append(url)
        fb = subprocess.run(fallback_cmd, capture_output=True, text=True, timeout=bounded + 180, check=False)
        if fb.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
            raise RuntimeError(f"Could not capture live stream: {fb.stderr.strip()[:300]}")
        return target

    return await asyncio.to_thread(_run_capture)


class ChunkedUploadManager:
    """Disk-backed chunked upload handler for multi-GB videos (zero OOM)."""

    def __init__(self, user_storage_root: Path):
        self.chunks_root = user_storage_root / "chunks"
        self.uploads_root = user_storage_root / "uploads"
        self.chunks_root.mkdir(parents=True, exist_ok=True)
        self.uploads_root.mkdir(parents=True, exist_ok=True)

    def init_upload(self, filename: str, total_size: int, total_chunks: int) -> dict:
        settings = get_settings()
        if total_size <= 0 or total_size > settings.max_upload_bytes:
            raise ValueError(
                f"File size must be between 1 byte and {settings.max_upload_bytes // (1024**3)} GB"
            )
        suffix = Path(filename).suffix.lower()
        if suffix not in ALLOWED_VIDEO_SUFFIXES:
            raise ValueError(f"Unsupported video format: {suffix or 'unknown'}")

        upload_id = uuid.uuid4().hex
        session_dir = self.chunks_root / upload_id
        session_dir.mkdir(parents=True, exist_ok=True)
        meta = {
            "upload_id": upload_id,
            "filename": Path(filename).name,
            "suffix": suffix,
            "total_size": total_size,
            "total_chunks": total_chunks,
        }
        (session_dir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return meta

    def write_chunk(self, upload_id: str, chunk_index: int, stream) -> int:
        session_dir = (self.chunks_root / Path(upload_id).name).resolve()
        if not session_dir.is_dir() or self.chunks_root.resolve() not in session_dir.parents:
            raise FileNotFoundError("Upload session not found")
        part_path = session_dir / f"part_{chunk_index:06d}"
        written = 0
        with part_path.open("wb") as out:
            while True:
                buf = stream.read(8 * 1024 * 1024)
                if not buf:
                    break
                out.write(buf)
                written += len(buf)
        return written

    def complete_upload(self, upload_id: str) -> tuple[Path, dict]:
        session_dir = (self.chunks_root / Path(upload_id).name).resolve()
        meta_path = session_dir / "meta.json"
        if not meta_path.is_file():
            raise FileNotFoundError("Upload session not found")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        total_chunks = int(meta["total_chunks"])
        parts = [session_dir / f"part_{i:06d}" for i in range(total_chunks)]
        missing = [i for i, p in enumerate(parts) if not p.is_file()]
        if missing:
            raise ValueError(f"Missing upload chunks: {missing[:5]}")

        dest = self.uploads_root / f"{upload_id[:12]}{meta['suffix']}"
        with dest.open("wb") as out:
            for part in parts:
                with part.open("rb") as inp:
                    shutil.copyfileobj(inp, out, length=8 * 1024 * 1024)
        shutil.rmtree(session_dir, ignore_errors=True)
        return dest, meta

