"""FFmpeg rendering engine for the interactive Clip Editor (filters, subtitle styling, SFX, BGM)."""
from __future__ import annotations

import logging
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from .live_and_large import probe_video_info

logger = logging.getLogger(__name__)

FONTS_DIR = Path(__file__).resolve().parent / "fonts"

FILTER_PRESETS = {
    "original": {"brightness": 0.0, "contrast": 1.0, "saturation": 1.0, "vignette": False, "warmth": 0.0},
    "cinematic": {"brightness": -0.03, "contrast": 1.15, "saturation": 0.88, "vignette": True, "warmth": 0.06},
    "vibrant": {"brightness": 0.03, "contrast": 1.12, "saturation": 1.35, "vignette": False, "warmth": 0.02},
    "warm": {"brightness": 0.02, "contrast": 1.05, "saturation": 1.1, "vignette": False, "warmth": 0.14},
    "cool": {"brightness": 0.0, "contrast": 1.08, "saturation": 0.95, "vignette": False, "warmth": -0.14},
    "noir": {"brightness": -0.02, "contrast": 1.28, "saturation": 0.0, "vignette": True, "warmth": 0.0},
    "high_contrast": {"brightness": 0.0, "contrast": 1.3, "saturation": 1.15, "vignette": False, "warmth": 0.0},
}


@dataclass
class SfxCue:
    path: Path
    time_seconds: float
    volume: float = 0.85


@dataclass
class VisualCue:
    path: Path
    start_seconds: float
    end_seconds: float
    opacity: float = 0.95


@dataclass
class SubtitleStyleOptions:
    enabled: bool = False
    text: str = ""
    text_color: str = "#FFFFFF"
    highlight_color: str = "#FACC15"
    outline_color: str = "#000000"
    font_name: str = "Inter"
    font_size: int = 54
    position: str = "bottom"  # bottom | center | top
    animation: str = "pop"    # none | pop | fade | slide_up | karaoke


@dataclass
class EditorRenderOptions:
    preset: str = "original"
    brightness: float = 0.0       # -0.5 to 0.5
    contrast: float = 1.0         # 0.5 to 2.0
    saturation: float = 1.0       # 0.0 to 2.5
    vignette: bool = False
    sharpness: float = 0.0        # 0.0 to 1.5
    warmth: float = 0.0           # -0.3 to 0.3
    voice_volume: float = 1.0     # 0.0 to 2.0
    bgm_path: Optional[Path] = None
    bgm_volume: float = 0.22      # 0.0 to 1.0
    sfx_cues: List[SfxCue] = field(default_factory=list)
    visual_cues: List[VisualCue] = field(default_factory=list)
    subtitles: SubtitleStyleOptions = field(default_factory=SubtitleStyleOptions)


def _hex_to_ass_bgr(hex_color: str) -> str:
    clean = (hex_color or "#FFFFFF").strip().lstrip("#")
    if len(clean) != 6:
        clean = "FFFFFF"
    r, g, b = clean[0:2], clean[2:4], clean[4:6]
    return f"&H00{b.upper()}{g.upper()}{r.upper()}"


def _format_ass_time(seconds: float) -> str:
    total_cs = max(0, int(round(seconds * 100)))
    cs = total_cs % 100
    total_s = total_cs // 100
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _build_custom_ass(sub: SubtitleStyleOptions, duration: float, dest: Path) -> Path:
    alignment = {"bottom": 2, "center": 5, "top": 8}.get(sub.position, 2)
    margin_v = 140 if sub.position in {"bottom", "top"} else 20
    primary = _hex_to_ass_bgr(sub.text_color)
    secondary = _hex_to_ass_bgr(sub.highlight_color)
    outline = _hex_to_ass_bgr(sub.outline_color)
    words = (sub.text or "").split()
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{sub.font_name},{sub.font_size},{primary},{secondary},{outline},&H64000000,"
        f"-1,0,0,0,100,100,0,0,1,4,1,{alignment},60,60,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events = []
    if words and duration > 0:
        chunk_size = 4
        chunks = [words[i : i + chunk_size] for i in range(0, len(words), chunk_size)]
        step = duration / len(chunks)
        for idx, chunk_words in enumerate(chunks):
            t0_sec = idx * step
            t1_sec = (idx + 1) * step
            t0 = _format_ass_time(t0_sec)
            t1 = _format_ass_time(t1_sec)
            safe_words = [w.replace("{", "").replace("}", "").replace("\n", " ") for w in chunk_words]
            line = " ".join(safe_words)
            if sub.animation == "pop":
                tagged = f"{{\\fscx70\\fscy70\\t(0,110,\\fscx110\\fscy110)\\t(110,190,\\fscx100\\fscy100)}}{line}"
            elif sub.animation == "fade":
                tagged = f"{{\\fad(160,160)}}{line}"
            elif sub.animation == "slide_up":
                y_target = 1660 if sub.position == "bottom" else (960 if sub.position == "center" else 220)
                tagged = f"{{\\fad(120,100)\\move(540,{y_target + 45},540,{y_target},0,180)}}{line}"
            elif sub.animation == "karaoke":
                k_cs = max(10, int((step * 100) / max(1, len(safe_words))))
                tagged = "".join(f"{{\\k{k_cs}}}{w} " for w in safe_words).strip()
            else:
                tagged = line
            events.append(f"Dialogue: 0,{t0},{t1},Default,,0,0,0,,{tagged}")
    dest.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return dest


def _has_audio_stream(video_path: Path) -> bool:
    res = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=index", "-of", "csv=p=0", str(video_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(res.stdout.strip())


def render_edited_clip(
    source_path: Path,
    output_path: Path,
    duration_seconds: float,
    opts: EditorRenderOptions,
) -> Path:
    """Apply color filters, optional ASS subtitles, BGM, and SFX cues in a single FFmpeg pass."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(source_path)]

    input_idx = 1
    bgm_idx: Optional[int] = None
    if opts.bgm_path and opts.bgm_path.is_file():
        cmd.extend(["-stream_loop", "-1", "-i", str(opts.bgm_path)])
        bgm_idx = input_idx
        input_idx += 1

    sfx_indices: list[tuple[int, SfxCue]] = []
    for cue in opts.sfx_cues:
        if cue.path.is_file():
            cmd.extend(["-i", str(cue.path)])
            sfx_indices.append((input_idx, cue))
            input_idx += 1

    visual_indices: list[tuple[int, VisualCue]] = []
    for vc in opts.visual_cues:
        if vc.path.is_file():
            s_t = max(0.0, vc.start_seconds)
            cmd.extend(["-itsoffset", f"{s_t:.3f}", "-i", str(vc.path)])
            visual_indices.append((input_idx, vc))
            input_idx += 1

    # Video base grade chain
    base_parts = [
        f"eq=brightness={opts.brightness:.3f}:contrast={opts.contrast:.3f}:saturation={opts.saturation:.3f}"
    ]
    if abs(opts.warmth) > 0.01:
        r_shift = opts.warmth
        b_shift = -opts.warmth
        base_parts.append(f"colorbalance=rs={r_shift:.3f}:bs={b_shift:.3f}:rm={r_shift*0.6:.3f}:bm={b_shift*0.6:.3f}")
    if opts.sharpness > 0.05:
        base_parts.append(f"unsharp=5:5:{opts.sharpness:.2f}:5:5:0.0")
    if opts.vignette:
        base_parts.append("vignette=PI/4")

    ass_tmp: Optional[Path] = None
    sub_filter = ""
    if opts.subtitles.enabled and opts.subtitles.text.strip():
        ass_tmp = output_path.with_suffix(".ass")
        _build_custom_ass(opts.subtitles, max(1.0, duration_seconds), ass_tmp)
        escaped_ass = str(ass_tmp).replace("\\", "/").replace(":", "\\:")
        escaped_fonts = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")
        sub_filter = f"subtitles='{escaped_ass}':fontsdir='{escaped_fonts}'"

    vf_filters: list[str] = []
    if visual_indices:
        v_info = probe_video_info(source_path)
        vid_w = v_info.width if v_info.width > 0 else 1080
        vid_h = v_info.height if v_info.height > 0 else 1920
        vf_filters.append(f"[0:v]{','.join(base_parts)}[v_cur0]")
        cur_lbl = "[v_cur0]"
        for pos, (v_idx, vc) in enumerate(visual_indices):
            s_t = max(0.0, vc.start_seconds)
            e_t = max(s_t + 0.2, vc.end_seconds)
            ov_lbl = f"[ov_{pos}]"
            next_lbl = f"[v_cur{pos + 1}]"
            vf_filters.append(
                f"[{v_idx}:v]format=rgba,scale={vid_w}:{vid_h}:flags=lanczos{ov_lbl}"
            )
            vf_filters.append(
                f"{cur_lbl}{ov_lbl}overlay=0:0:enable='between(t,{s_t:.3f},{e_t:.3f})':eof_action=pass{next_lbl}"
            )
            cur_lbl = next_lbl
        if sub_filter:
            vf_filters.append(f"{cur_lbl}{sub_filter}[v_out]")
        else:
            vf_filters.append(f"{cur_lbl}null[v_out]")
        vf_chain_complex = ";".join(vf_filters)
    else:
        all_parts = list(base_parts)
        if sub_filter:
            all_parts.append(sub_filter)
        vf_chain_complex = f"[0:v]{','.join(all_parts)}[v_out]"

    # Audio filter_complex
    has_orig_audio = _has_audio_stream(source_path)
    audio_labels: list[str] = []
    af_parts: list[str] = []

    if has_orig_audio:
        af_parts.append(f"[0:a]volume={opts.voice_volume:.2f}[a_voice]")
        audio_labels.append("[a_voice]")
    if bgm_idx is not None:
        af_parts.append(f"[{bgm_idx}:a]volume={opts.bgm_volume:.2f}[a_bgm]")
        audio_labels.append("[a_bgm]")
    for pos, (s_idx, cue) in enumerate(sfx_indices):
        delay_ms = max(0, int(cue.time_seconds * 1000))
        lbl = f"[a_sfx_{pos}]"
        af_parts.append(f"[{s_idx}:a]adelay={delay_ms}|{delay_ms},volume={cue.volume:.2f}{lbl}")
        audio_labels.append(lbl)

    if len(audio_labels) > 1:
        joined = "".join(audio_labels)
        af_parts.append(f"{joined}amix=inputs={len(audio_labels)}:duration=first:dropout_transition=2:normalize=0[a_out]")
        filter_complex = vf_chain_complex + ";" + ";".join(af_parts)
        cmd.extend(["-filter_complex", filter_complex, "-map", "[v_out]", "-map", "[a_out]"])
    elif len(audio_labels) == 1:
        filter_complex = vf_chain_complex + ";" + ";".join(af_parts)
        cmd.extend(["-filter_complex", filter_complex, "-map", "[v_out]", "-map", audio_labels[0]])
    else:
        cmd.extend(["-filter_complex", vf_chain_complex, "-map", "[v_out]"])

    cmd.extend([
        "-t", f"{max(1.0, duration_seconds):.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(output_path),
    ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not output_path.is_file():
            raise RuntimeError(f"FFmpeg editor render failed: {res.stderr.strip()[:400]}")
    finally:
        if ass_tmp and ass_tmp.is_file():
            ass_tmp.unlink(missing_ok=True)

    return output_path

