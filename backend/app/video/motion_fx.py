"""Context-aware motion-graphic & synced SFX planner + RGBA renderer.

Analyzes the clip transcript (via PydanticAI when configured, or smart clause
extraction fallback) to plan paired Visual Motion Graphics + SFX cues inspired
by OrionEdits' Spiral, Layercut, Billboard, Eclipse, Aurora, Explainer, Retro,
and Wine styles — rendering clean fluted-glass cutaways, animated step cards,
typing search pills with cursor clicks, and compact corner checklists.
"""
from __future__ import annotations

import logging
import math
import re
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple

import cv2
import numpy as np
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

STYLE_THEMES: Dict[str, Dict[str, object]] = {
    "spiral": {
        "label": "Spiral",
        "accent_bgr": (129, 185, 16),       # Emerald green (#10B981)
        "accent_hex": "#10B981",
        "rib_dark_bgr": (14, 24, 14),
        "rib_light_bgr": (42, 72, 28),
        "card_bg_bgr": (232, 238, 228),
        "card_fg_bgr": (22, 26, 22),
        "filter_preset": "cinematic",
        "sub_color": "#FFFFFF",
        "sub_highlight": "#34D399",
        "sub_font": "Sora",
        "sub_animation": "pop",
    },
    "layercut": {
        "label": "Layercut",
        "accent_bgr": (228, 228, 231),      # Silver
        "accent_hex": "#E4E4E7",
        "rib_dark_bgr": (14, 14, 18),
        "rib_light_bgr": (44, 44, 52),
        "card_bg_bgr": (26, 26, 30),
        "card_fg_bgr": (245, 245, 247),
        "filter_preset": "cinematic",
        "sub_color": "#FFFFFF",
        "sub_highlight": "#E4E4E7",
        "sub_font": "Inter",
        "sub_animation": "slide_up",
    },
    "billboard": {
        "label": "Billboard",
        "accent_bgr": (53, 230, 217),       # Neon lemon
        "accent_hex": "#D9E635",
        "rib_dark_bgr": (12, 14, 10),
        "rib_light_bgr": (42, 52, 20),
        "card_bg_bgr": (22, 24, 18),
        "card_fg_bgr": (245, 248, 235),
        "filter_preset": "high_contrast",
        "sub_color": "#FFFFFF",
        "sub_highlight": "#D9E635",
        "sub_font": "BebasNeue",
        "sub_animation": "karaoke",
    },
    "eclipse": {
        "label": "Eclipse",
        "accent_bgr": (246, 130, 59),       # Cobalt blue
        "accent_hex": "#3B82F6",
        "rib_dark_bgr": (10, 14, 24),
        "rib_light_bgr": (28, 48, 86),
        "card_bg_bgr": (20, 24, 34),
        "card_fg_bgr": (245, 247, 255),
        "filter_preset": "cool",
        "sub_color": "#FFFFFF",
        "sub_highlight": "#60A5FA",
        "sub_font": "Anton",
        "sub_animation": "pop",
    },
    "aurora": {
        "label": "Aurora",
        "accent_bgr": (71, 191, 251),       # Warm gold
        "accent_hex": "#FBBF24",
        "rib_dark_bgr": (18, 14, 10),
        "rib_light_bgr": (64, 48, 22),
        "card_bg_bgr": (28, 24, 18),
        "card_fg_bgr": (250, 244, 230),
        "filter_preset": "warm",
        "sub_color": "#FFFBEB",
        "sub_highlight": "#FBBF24",
        "sub_font": "Poppins",
        "sub_animation": "karaoke",
    },
    "explainer": {
        "label": "Explainer",
        "accent_bgr": (113, 113, 248),      # Coral
        "accent_hex": "#F87171",
        "rib_dark_bgr": (24, 22, 22),
        "rib_light_bgr": (56, 46, 46),
        "card_bg_bgr": (242, 242, 245),
        "card_fg_bgr": (24, 24, 27),
        "filter_preset": "warm",
        "sub_color": "#FFFFFF",
        "sub_highlight": "#F87171",
        "sub_font": "DMSans",
        "sub_animation": "slide_up",
    },
    "retro": {
        "label": "Retro",
        "accent_bgr": (68, 68, 239),        # Retro red
        "accent_hex": "#EF4444",
        "rib_dark_bgr": (22, 16, 14),
        "rib_light_bgr": (68, 36, 28),
        "card_bg_bgr": (224, 236, 244),
        "card_fg_bgr": (28, 22, 18),
        "filter_preset": "warm",
        "sub_color": "#FEF3C7",
        "sub_highlight": "#EF4444",
        "sub_font": "ArchivoBlack",
        "sub_animation": "pop",
    },
    "wine": {
        "label": "Wine",
        "accent_bgr": (85, 45, 190),        # Wine red
        "accent_hex": "#E11D48",
        "rib_dark_bgr": (22, 10, 16),
        "rib_light_bgr": (68, 22, 38),
        "card_bg_bgr": (34, 16, 24),
        "card_fg_bgr": (255, 241, 242),
        "filter_preset": "cinematic",
        "sub_color": "#FFF1F2",
        "sub_highlight": "#FBBF24",
        "sub_font": "Montserrat",
        "sub_animation": "karaoke",
    },
}


class PlannedBeat(BaseModel):
    beat_type: Literal["fluted_steps", "search_click", "checklist_card"] = "fluted_steps"
    start_seconds: float = Field(ge=0.0)
    end_seconds: float = Field(gt=0.5)
    headline: str = Field(max_length=42)
    items: List[str] = Field(default_factory=list, max_length=3)
    sfx_kind: Literal["whoosh", "boom", "pop", "ding", "riser", "success"] = "whoosh"


class AutoEnhancePlan(BaseModel):
    beats: List[PlannedBeat] = Field(default_factory=list, max_length=4)


@dataclass
class GeneratedVisualCue:
    id: str
    kind: str
    label: str
    filename: str
    preview_filename: str
    path: Path
    preview_path: Path
    start_seconds: float
    end_seconds: float
    sfx_kind: str
    opacity: float = 0.96


def _ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _draw_rounded_rect(
    img: np.ndarray,
    pt1: Tuple[int, int],
    pt2: Tuple[int, int],
    color: Tuple[int, ...],
    radius: int = 24,
) -> None:
    x1, y1 = pt1
    x2, y2 = pt2
    r = max(2, min(radius, (x2 - x1) // 2, (y2 - y1) // 2))
    cv2.rectangle(img, (x1 + r, y1), (x2 - r, y2), color, -1, cv2.LINE_AA)
    cv2.rectangle(img, (x1, y1 + r), (x2, y2 - r), color, -1, cv2.LINE_AA)
    for cx, cy in [(x1 + r, y1 + r), (x2 - r, y1 + r), (x1 + r, y2 - r), (x2 - r, y2 - r)]:
        cv2.circle(img, (cx, cy), r, color, -1, cv2.LINE_AA)


def _make_fluted_glass_bg(w: int, h: int, dark_bgr: Tuple[int, int, int], light_bgr: Tuple[int, int, int], phase: float) -> np.ndarray:
    """Create a Spiral-style vertical ribbed/fluted glass background."""
    xs = np.arange(w, dtype=np.float32)
    rib_w = 42.0
    # Smooth sawtooth/sine shading per vertical rib
    rib_u = (xs % rib_w) / rib_w
    rib_shade = 0.25 + 0.75 * np.sin(rib_u * math.pi) ** 1.4
    # Subtle horizontal wave sweep
    wave = 0.55 + 0.45 * np.sin((xs / w) * 2.2 * math.pi + phase * 2.0)
    mix = np.clip(rib_shade * wave, 0.0, 1.0)[None, :, None]

    dark = np.array(dark_bgr, dtype=np.float32)[None, None, :]
    light = np.array(light_bgr, dtype=np.float32)[None, None, :]
    row = (dark * (1.0 - mix) + light * mix).astype(np.uint8)
    bg = np.repeat(row, h, axis=0)

    # Subtle dot matrix at bottom
    for gx in range(36, w, 44):
        for gy in range(h - 340, h - 40, 44):
            cv2.circle(bg, (gx, gy), 2, (190, 210, 195), -1, cv2.LINE_AA)
    return bg


def _encode_rgba_mov(frames: List[np.ndarray], fps: int, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    h, w = frames[0].shape[:2]
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgra",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-c:v", "png", "-pix_fmt", "rgba",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    for fr in frames:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        err = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        raise RuntimeError(f"FFmpeg RGBA encode failed: {err[-400:]}")


def _render_fluted_steps(
    headline: str,
    items: List[str],
    style: str,
    duration: float,
    out_mov: Path,
    out_prev: Path,
) -> None:
    """Full-screen Spiral-style fluted glass cutaway with 01/02/03 floating cards."""
    theme = STYLE_THEMES.get(style, STYLE_THEMES["spiral"])
    accent = theme["accent_bgr"]  # type: ignore[assignment]
    dark_bg = theme["rib_dark_bgr"]  # type: ignore[assignment]
    light_bg = theme["rib_light_bgr"]  # type: ignore[assignment]
    card_bg = theme["card_bg_bgr"]  # type: ignore[assignment]
    card_fg = theme["card_fg_bgr"]  # type: ignore[assignment]

    w, h, fps = 1080, 1920, 24
    n_frames = max(16, int(round(duration * fps)))
    steps = (items or [headline, "Build Value", "Own Outcome"])[:3]
    frames: List[np.ndarray] = []
    mid = n_frames // 2

    for i in range(n_frames):
        p = i / max(1, n_frames - 1)
        alpha_env = min(1.0, p / 0.12) * min(1.0, (1.0 - p) / 0.12)
        bg = _make_fluted_glass_bg(w, h, dark_bg, light_bg, p)
        img = np.zeros((h, w, 4), dtype=np.uint8)
        img[:, :, :3] = bg
        img[:, :, 3] = int(250 * alpha_env)

        # Glowing spiral spline across background
        pts = []
        for x in range(80, w - 80, 16):
            nx = (x - 80) / (w - 160)
            y = int(960 + 280 * math.sin(nx * 2.1 * math.pi + p * 1.4) - 220 * (nx - 0.5))
            pts.append([x, y])
        cv2.polylines(img, [np.array(pts, dtype=np.int32)], False, (*accent, int(210 * alpha_env)), 6, cv2.LINE_AA)

        # Top section headline
        cv2.putText(
            img,
            headline.upper()[:28],
            (110, 360),
            cv2.FONT_HERSHEY_DUPLEX,
            1.35,
            (255, 255, 255, int(245 * alpha_env)),
            3,
            cv2.LINE_AA,
        )

        # Floating tilted/staggered step cards (01, 02, 03)
        for idx, text in enumerate(steps):
            appear_t = max(0.0, min(1.0, (p - idx * 0.16) / 0.22))
            if appear_t <= 0.01:
                continue
            e = _ease_out(appear_t)
            slide_y = int((1.0 - e) * 70)
            cx1 = 130 + (idx % 2) * 55
            cy1 = 520 + idx * 255 + slide_y
            cx2, cy2 = cx1 + 760, cy1 + 195
            ca = int(245 * alpha_env * appear_t)

            _draw_rounded_rect(img, (cx1, cy1), (cx2, cy2), (*card_bg, ca), radius=28)
            _draw_rounded_rect(img, (cx1 + 28, cy1 + 32), (cx1 + 118, cy1 + 104), (*accent, ca), radius=16)
            cv2.putText(img, f"0{idx + 1}", (cx1 + 44, cy1 + 82), cv2.FONT_HERSHEY_DUPLEX, 1.05, (15, 18, 15, ca), 2, cv2.LINE_AA)
            cv2.putText(img, text[:26], (cx1 + 148, cy1 + 84), cv2.FONT_HERSHEY_SIMPLEX, 1.05, (*card_fg, ca), 2, cv2.LINE_AA)
            cv2.line(img, (cx1 + 28, cy2 - 36), (cx2 - 28, cy2 - 36), (*accent, int(180 * alpha_env * appear_t)), 4, cv2.LINE_AA)

        frames.append(img)
        if i == mid:
            out_prev.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(out_prev), img[:, :, :3])

    _encode_rgba_mov(frames, fps, out_mov)


def _render_search_click(
    headline: str,
    style: str,
    duration: float,
    out_mov: Path,
    out_prev: Path,
) -> None:
    """Full-screen Spiral-style fluted glass with concentric rings, typing pill & cursor click."""
    theme = STYLE_THEMES.get(style, STYLE_THEMES["spiral"])
    accent = theme["accent_bgr"]  # type: ignore[assignment]
    dark_bg = theme["rib_dark_bgr"]  # type: ignore[assignment]
    light_bg = theme["rib_light_bgr"]  # type: ignore[assignment]

    w, h, fps = 1080, 1920, 24
    n_frames = max(16, int(round(duration * fps)))
    query = (headline or "where is the value")[:24]
    frames: List[np.ndarray] = []
    mid = n_frames // 2

    for i in range(n_frames):
        p = i / max(1, n_frames - 1)
        alpha_env = min(1.0, p / 0.12) * min(1.0, (1.0 - p) / 0.12)
        bg = _make_fluted_glass_bg(w, h, dark_bg, light_bg, p)
        img = np.zeros((h, w, 4), dtype=np.uint8)
        img[:, :, :3] = bg
        img[:, :, 3] = int(250 * alpha_env)

        # Concentric target rings
        for r in [220, 320, 420, 520]:
            cv2.circle(img, (540, 920), int(r + 12 * math.sin(p * 4)), (*accent, int(90 * alpha_env)), 2, cv2.LINE_AA)

        # Central white pill button
        clicked = p >= 0.62
        scale_bump = 0.96 if 0.62 <= p <= 0.72 else 1.0
        pw = int(760 * scale_bump)
        ph = int(130 * scale_bump)
        px1, py1 = (w - pw) // 2, 920 - ph // 2
        px2, py2 = px1 + pw, py1 + ph
        _draw_rounded_rect(img, (px1, py1), (px2, py2), (245, 248, 245, int(248 * alpha_env)), radius=60)

        chars = max(1, int(len(query) * min(1.0, p / 0.55)))
        typed = query[:chars] + ("|" if (not clicked and (i // 5) % 2 == 0) else "")
        cv2.putText(img, typed, (px1 + 52, py1 + 80), cv2.FONT_HERSHEY_SIMPLEX, 1.15, (20, 24, 22, int(250 * alpha_env)), 3, cv2.LINE_AA)

        # Animated cursor arrow moving to pill & clicking
        cur_t = _ease_out(min(1.0, p / 0.58))
        cx = int(860 - 170 * cur_t)
        cy = int(1180 - 210 * cur_t)
        arrow = np.array([[cx, cy], [cx, cy + 56], [cx + 16, cy + 44], [cx + 36, cy + 58], [cx + 44, cy + 48], [cx + 24, cy + 34], [cx + 42, cy + 28]], dtype=np.int32)
        cv2.fillPoly(img, [arrow], (255, 255, 255, int(250 * alpha_env)))
        cv2.polylines(img, [arrow], True, (*accent, int(250 * alpha_env)), 3, cv2.LINE_AA)

        if clicked:
            ring_r = int(20 + 65 * ((p - 0.62) / 0.38))
            cv2.circle(img, (cx, cy), ring_r, (*accent, int(180 * (1.0 - (p - 0.62) / 0.38))), 4, cv2.LINE_AA)

        frames.append(img)
        if i == mid:
            out_prev.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(out_prev), img[:, :, :3])

    _encode_rgba_mov(frames, fps, out_mov)


def _render_checklist_corner(
    headline: str,
    items: List[str],
    style: str,
    duration: float,
    out_mov: Path,
    out_prev: Path,
) -> None:
    """Compact glass checklist card tucked in top-left corner (never blocks face/captions)."""
    theme = STYLE_THEMES.get(style, STYLE_THEMES["spiral"])
    accent = theme["accent_bgr"]  # type: ignore[assignment]
    card_bg = theme["card_bg_bgr"]  # type: ignore[assignment]
    card_fg = theme["card_fg_bgr"]  # type: ignore[assignment]

    w, h, fps = 1080, 1920, 24
    n_frames = max(14, int(round(duration * fps)))
    rows = (items or ["Build Relationships", "Sell Product", "Own Outcome"])[:3]
    frames: List[np.ndarray] = []
    mid = n_frames // 2

    for i in range(n_frames):
        p = i / max(1, n_frames - 1)
        alpha_env = min(1.0, p / 0.14) * min(1.0, (1.0 - p) / 0.14)
        slide_x = int((1.0 - _ease_out(min(1.0, p / 0.25))) * -90)
        ca = int(238 * alpha_env)

        img = np.zeros((h, w, 4), dtype=np.uint8)
        x1, y1, x2, y2 = 54 + slide_x, 120, 560 + slide_x, 120 + 110 + len(rows) * 76
        _draw_rounded_rect(img, (x1, y1), (x2, y2), (*card_bg, ca), radius=26)
        cv2.putText(img, headline.upper()[:20], (x1 + 26, y1 + 52), cv2.FONT_HERSHEY_DUPLEX, 0.85, (*accent, ca), 2, cv2.LINE_AA)

        for r_idx, row in enumerate(rows):
            ry = y1 + 105 + r_idx * 72
            checked = p >= 0.22 + r_idx * 0.2
            cv2.circle(img, (x1 + 42, ry - 10), 16, (*accent, ca), -1 if checked else 2, cv2.LINE_AA)
            cv2.putText(img, row[:22], (x1 + 74, ry), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (*card_fg, ca), 2, cv2.LINE_AA)

        frames.append(img)
        if i == mid:
            out_prev.parent.mkdir(parents=True, exist_ok=True)
            crop = img[y1:y2, max(0, x1):x2, :3]
            if crop.size > 0:
                cv2.imwrite(str(out_prev), crop)

    _encode_rgba_mov(frames, fps, out_mov)


def _build_timed_transcript_lines(
    transcript: str, duration: float
) -> List[Tuple[float, float, str]]:
    """Split transcript into word-proportional timed 1-2 line segments across [0, duration]."""
    clean = re.sub(r"\s+", " ", (transcript or "")).strip()
    if not clean:
        return [(0.0, max(4.0, duration), "Key Takeaway")]

    raw_clauses = [
        c.strip()
        for c in re.split(r"(?<=[.!?])\s+|,\s+", clean)
        if len(c.strip()) >= 4
    ]
    if not raw_clauses:
        raw_clauses = [clean]

    # Merge very short clauses so each line is ~6-14 words
    lines: List[str] = []
    buf: List[str] = []
    for cl in raw_clauses:
        buf.append(cl)
        if len(" ".join(buf).split()) >= 7:
            lines.append(" ".join(buf))
            buf = []
    if buf:
        if lines and len(buf[0].split()) < 4:
            lines[-1] = f"{lines[-1]} {' '.join(buf)}"
        else:
            lines.append(" ".join(buf))

    total_words = max(1, sum(len(ln.split()) for ln in lines))
    timed: List[Tuple[float, float, str]] = []
    cursor = 0.0
    for ln in lines:
        w_cnt = max(1, len(ln.split()))
        seg_dur = (w_cnt / total_words) * duration
        start_t = round(cursor, 2)
        end_t = round(min(duration, cursor + seg_dur), 2)
        timed.append((start_t, end_t, ln))
        cursor += seg_dur
    return timed


async def plan_auto_enhance_beats(transcript: str, duration: float, style: str) -> AutoEnhancePlan:
    """Use configured PydanticAI model to plan context-aware visual + SFX beats synced to spoken lines."""
    dur = max(6.0, float(duration or 15.0))
    clean = (transcript or "").strip()
    timed_lines = _build_timed_transcript_lines(clean, dur)
    timed_block = "\n".join(f"[{s:05.2f}s - {e:05.2f}s] {txt}" for s, e, txt in timed_lines)

    try:
        from pydantic_ai import Agent
        from .ai import _build_model_chain, get_config
        from .runtime_settings import apply_settings_to_process_env

        cfg = get_config()
        apply_settings_to_process_env(cfg)
        model = _build_model_chain(cfg)

        prompt = (
            f"You are a senior short-form video editor designing '{style}' motion graphics for a {dur:.1f}s vertical reel.\n"
            f"Below is the timed transcript. Pick 3 exact moments (strictly non-overlapping, within 0.5s to {dur - 0.6:.1f}s).\n"
            f"CRITICAL SYNC RULE: For each beat at start_seconds, read the 1-2 lines spoken RIGHT BEFORE and AT start_seconds, "
            f"and generate the headline, items, and search query directly from those exact words so the graphic matches what the speaker just said.\n"
            f"1. One 'checklist_card' (2.2-3.0s, compact corner card with 2-3 short 2-3 word takeaways from the preceding 1-2 lines).\n"
            f"2. One 'fluted_steps' (2.5-3.4s, full-screen 3-step summary card from the preceding 1-2 lines).\n"
            f"3. One 'search_click' (2.2-3.0s, animated typing search bar with a 2-4 word question/payoff from the preceding 1-2 lines).\n"
            f"Pick the best matching 'sfx_kind' ('whoosh', 'boom', 'pop', 'ding', 'riser', 'success') for each beat.\n\n"
            f"TIMED TRANSCRIPT:\n{timed_block[:3200]}"
        )
        agent = Agent(model=model, output_type=AutoEnhancePlan)
        res = await agent.run(prompt)
        if res.output and res.output.beats:
            return res.output
    except Exception as exc:
        logger.info("LLM auto-enhance planner fallback (%s)", exc)

    # Deterministic context-aware fallback using 1-2 preceding timed lines
    def short_phrase(s: str, max_words: int = 3) -> str:
        stop = {"this", "that", "with", "from", "your", "they", "have", "what", "when", "then", "just", "very"}
        words = [w for w in re.findall(r"[A-Za-z0-9']+", s) if len(w) > 2 and w.lower() not in stop]
        if not words:
            words = re.findall(r"[A-Za-z0-9']+", s)
        return " ".join(words[:max_words]).title() or "Key Point"

    def context_window(idx: int) -> List[str]:
        lo = max(0, idx - 2)
        return [timed_lines[j][2] for j in range(lo, idx + 1)]

    n = len(timed_lines)
    idx1 = min(n - 1, max(0, n // 6))
    s1 = round(max(0.5, timed_lines[idx1][0]), 2)
    ctx1 = context_window(idx1)
    beats = [
        PlannedBeat(
            beat_type="checklist_card",
            start_seconds=s1,
            end_seconds=round(min(dur - 1.5, s1 + 2.8), 2),
            headline=short_phrase(ctx1[-1], 2),
            items=[short_phrase(line, 3) for line in ctx1[-2:]],
            sfx_kind="pop",
        )
    ]

    if dur >= 10.0 and n >= 2:
        idx2 = min(n - 1, max(idx1 + 1, n // 2))
        s2 = round(max(beats[-1].end_seconds + 0.6, timed_lines[idx2][0]), 2)
        if s2 + 2.2 < dur - 0.8:
            ctx2 = context_window(idx2)
            beats.append(
                PlannedBeat(
                    beat_type="fluted_steps",
                    start_seconds=s2,
                    end_seconds=round(min(dur - 0.8, s2 + 3.0), 2),
                    headline=short_phrase(ctx2[-1], 3),
                    items=[short_phrase(line, 3) for line in ctx2[-3:]],
                    sfx_kind="whoosh",
                )
            )

    if dur >= 15.0 and n >= 3:
        idx3 = min(n - 1, max(1, int(n * 0.82)))
        s3 = round(max(beats[-1].end_seconds + 0.6, timed_lines[idx3][0]), 2)
        if s3 + 1.8 < dur - 0.4:
            ctx3 = context_window(idx3)
            beats.append(
                PlannedBeat(
                    beat_type="search_click",
                    start_seconds=s3,
                    end_seconds=round(min(dur - 0.3, s3 + 2.6), 2),
                    headline=short_phrase(ctx3[-1], 4),
                    items=[],
                    sfx_kind="ding",
                )
            )

    return AutoEnhancePlan(beats=beats)


def render_planned_visual_cues(
    plan: AutoEnhancePlan,
    style: str,
    out_dir: Path,
) -> List[GeneratedVisualCue]:
    """Render each planned beat into a transparent RGBA .mov + PNG preview."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cues: List[GeneratedVisualCue] = []

    for beat in plan.beats:
        dur = max(1.2, beat.end_seconds - beat.start_seconds)
        uid = uuid.uuid4().hex[:6]
        mov_name = f"mg_{style}_{uid}.mov"
        prev_name = f"mg_{style}_{uid}_prev.png"
        mov_path = out_dir / mov_name
        prev_path = out_dir / prev_name

        if beat.beat_type == "fluted_steps":
            _render_fluted_steps(beat.headline, beat.items, style, dur, mov_path, prev_path)
        elif beat.beat_type == "search_click":
            _render_search_click(beat.headline, style, dur, mov_path, prev_path)
        else:
            _render_checklist_corner(beat.headline, beat.items, style, dur, mov_path, prev_path)

        cues.append(
            GeneratedVisualCue(
                id=uuid.uuid4().hex,
                kind=beat.beat_type,
                label=beat.headline,
                filename=mov_name,
                preview_filename=prev_name,
                path=mov_path,
                preview_path=prev_path,
                start_seconds=round(beat.start_seconds, 2),
                end_seconds=round(beat.end_seconds, 2),
                sfx_kind=beat.sfx_kind,
            )
        )
    return cues
