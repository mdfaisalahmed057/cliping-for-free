"""Phase 5 & 6: Narration-aware animation, diagram, chart & motion-graphic renderers.

Renders three distinct visual categories into 1080x1920 RGBA QuickTime (.mov)
overlays + PNG previews:
  A. Photography (zoom_in, zoom_out, pan_horizontal, pan_vertical)
  B. Conceptual Diagrams (progressive node-and-edge reveal with data flow pulses)
  C. Motion Graphics (fluted_steps, search_click, checklist_card, stat_counter)
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

STYLE_PALETTES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "spiral": {
        "accent": (129, 185, 16),     # Emerald green
        "rib_dark": (14, 24, 14),
        "rib_light": (42, 72, 28),
        "card_bg": (232, 238, 228),
        "card_fg": (22, 26, 22),
    },
    "layercut": {
        "accent": (228, 228, 231),    # Silver
        "rib_dark": (14, 14, 18),
        "rib_light": (44, 44, 52),
        "card_bg": (26, 26, 30),
        "card_fg": (245, 245, 247),
    },
    "billboard": {
        "accent": (53, 230, 217),     # Neon lemon
        "rib_dark": (12, 14, 10),
        "rib_light": (42, 52, 20),
        "card_bg": (22, 24, 18),
        "card_fg": (245, 248, 235),
    },
    "eclipse": {
        "accent": (246, 130, 59),     # Cobalt blue
        "rib_dark": (10, 14, 24),
        "rib_light": (28, 48, 86),
        "card_bg": (20, 24, 34),
        "card_fg": (245, 247, 255),
    },
    "aurora": {
        "accent": (71, 191, 251),     # Warm gold
        "rib_dark": (18, 14, 10),
        "rib_light": (64, 48, 22),
        "card_bg": (28, 24, 18),
        "card_fg": (250, 244, 230),
    },
    "explainer": {
        "accent": (113, 113, 248),    # Coral
        "rib_dark": (24, 22, 22),
        "rib_light": (56, 46, 46),
        "card_bg": (242, 242, 245),
        "card_fg": (24, 24, 27),
    },
    "retro": {
        "accent": (68, 68, 239),      # Retro red
        "rib_dark": (22, 16, 14),
        "rib_light": (68, 36, 28),
        "card_bg": (224, 236, 244),
        "card_fg": (28, 22, 18),
    },
    "wine": {
        "accent": (85, 45, 190),      # Wine red
        "rib_dark": (22, 10, 16),
        "rib_light": (68, 22, 38),
        "card_bg": (34, 16, 24),
        "card_fg": (255, 241, 242),
    },
}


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


def _rounded_mask(w: int, h: int, radius: int) -> np.ndarray:
    mask = np.zeros((h, w), dtype=np.uint8)
    _draw_rounded_rect(mask, (0, 0), (w, h), (255,), radius=radius)
    return mask


def _fluted_bg(w: int, h: int, dark: Tuple[int, int, int], light: Tuple[int, int, int], phase: float) -> np.ndarray:
    xs = np.arange(w, dtype=np.float32)
    rib_u = (xs % 42.0) / 42.0
    rib_shade = 0.25 + 0.75 * np.sin(rib_u * math.pi) ** 1.4
    wave = 0.55 + 0.45 * np.sin((xs / w) * 2.2 * math.pi + phase * 2.0)
    mix = np.clip(rib_shade * wave, 0.0, 1.0)[None, :, None]
    d_arr = np.array(dark, dtype=np.float32)[None, None, :]
    l_arr = np.array(light, dtype=np.float32)[None, None, :]
    row = (d_arr * (1.0 - mix) + l_arr * mix).astype(np.uint8)
    return np.repeat(row, h, axis=0)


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
    if proc.wait() != 0:
        err = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        raise RuntimeError(f"FFmpeg RGBA encode failed: {err[-400:]}")


def render_photo_scene(
    photo_path: Path,
    label: str,
    motion_preset: str,
    style: str,
    duration: float,
    out_mov: Path,
    out_prev: Path,
) -> None:
    """Animate a real photograph with narration-appropriate camera motion."""
    pal = STYLE_PALETTES.get(style, STYLE_PALETTES["spiral"])
    accent = pal["accent"]
    w, h, fps = 1080, 1920, 24
    n_frames = max(14, int(round(duration * fps)))
    src = cv2.imread(str(photo_path))
    if src is None:
        raise ValueError(f"Unreadable photo: {photo_path}")

    card_w, card_h = 900, 560
    mask = _rounded_mask(card_w, card_h, 30)
    sh, sw = src.shape[:2]
    frames: List[np.ndarray] = []
    mid = n_frames // 2

    for i in range(n_frames):
        p = i / max(1, n_frames - 1)
        alpha_env = min(1.0, p / 0.14) * min(1.0, (1.0 - p) / 0.14)
        slide_y = int((1.0 - _ease_out(min(1.0, p / 0.22))) * 60)

        # Compute camera crop based on motion_preset
        if motion_preset == "zoom_out":
            zoom = 1.18 - 0.14 * p
            pan_x, pan_y = 0.5, 0.5
        elif motion_preset == "pan_horizontal":
            zoom = 1.14
            pan_x, pan_y = 0.25 + 0.5 * p, 0.5
        elif motion_preset == "pan_vertical":
            zoom = 1.14
            pan_x, pan_y = 0.5, 0.25 + 0.5 * p
        else:  # zoom_in
            zoom = 1.02 + 0.15 * p
            pan_x, pan_y = 0.5, 0.5

        target_ar = card_w / card_h
        if sw / sh > target_ar:
            base_h = sh
            base_w = int(sh * target_ar)
        else:
            base_w = sw
            base_h = int(sw / target_ar)

        cw = max(20, int(base_w / zoom))
        ch = max(20, int(base_h / zoom))
        x0 = max(0, min(sw - cw, int((sw - cw) * pan_x)))
        y0 = max(0, min(sh - ch, int((sh - ch) * pan_y)))
        cropped = cv2.resize(src[y0 : y0 + ch, x0 : x0 + cw], (card_w, card_h), interpolation=cv2.INTER_AREA)
        cropped[-80:, :] = (cropped[-80:, :].astype(np.float32) * 0.45).astype(np.uint8)

        img = np.zeros((h, w, 4), dtype=np.uint8)
        x1, y1 = (w - card_w) // 2, 165 + slide_y
        x2, y2 = x1 + card_w, y1 + card_h

        roi = img[y1:y2, x1:x2]
        m_bool = mask > 0
        roi[m_bool, :3] = cropped[m_bool]
        roi[m_bool, 3] = int(248 * alpha_env)
        cv2.rectangle(img, (x1, y1), (x2, y2), (*accent, int(215 * alpha_env)), 4, cv2.LINE_AA)
        cv2.putText(img, label.upper()[:28], (x1 + 28, y2 - 28), cv2.FONT_HERSHEY_DUPLEX, 0.85, (255, 255, 255, int(245 * alpha_env)), 2, cv2.LINE_AA)

        frames.append(img)
        if i == mid:
            out_prev.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(out_prev), cropped)

    _encode_rgba_mov(frames, fps, out_mov)


def render_diagram_scene(
    title: str,
    nodes: List[str],
    edges: List[List[int]],
    style: str,
    duration: float,
    out_mov: Path,
    out_prev: Path,
) -> None:
    """Render an animated conceptual architecture/system diagram with flowing data pulses."""
    pal = STYLE_PALETTES.get(style, STYLE_PALETTES["spiral"])
    accent = pal["accent"]
    card_bg = pal["card_bg"]
    card_fg = pal["card_fg"]
    w, h, fps = 1080, 1920, 24
    n_frames = max(16, int(round(duration * fps)))
    node_list = (nodes or ["Input", "Process", "Output"])[:4]
    edge_list = edges or [[i, i + 1] for i in range(len(node_list) - 1)]

    frames: List[np.ndarray] = []
    mid = n_frames // 2

    # Position nodes vertically in a clean staggered flow
    coords: List[Tuple[int, int]] = []
    start_y = 480
    step_y = 240 if len(node_list) <= 3 else 190
    for idx in range(len(node_list)):
        nx = 540 + (120 if idx % 2 == 1 else -120) if len(node_list) > 2 else 540
        coords.append((nx, start_y + idx * step_y))

    for i in range(n_frames):
        p = i / max(1, n_frames - 1)
        alpha_env = min(1.0, p / 0.12) * min(1.0, (1.0 - p) / 0.12)
        bg = _fluted_bg(w, h, pal["rib_dark"], pal["rib_light"], p)

        img = np.zeros((h, w, 4), dtype=np.uint8)
        img[:, :, :3] = bg
        img[:, :, 3] = int(248 * alpha_env)

        cv2.putText(img, title.upper()[:28], (100, 320), cv2.FONT_HERSHEY_DUPLEX, 1.25, (255, 255, 255, int(245 * alpha_env)), 3, cv2.LINE_AA)

        # Draw edges + animated data pulse
        for e_idx, edge in enumerate(edge_list):
            if len(edge) < 2 or edge[0] >= len(coords) or edge[1] >= len(coords):
                continue
            p1, p2 = coords[edge[0]], coords[edge[1]]
            cv2.line(img, p1, p2, (*accent, int(150 * alpha_env)), 5, cv2.LINE_AA)
            pulse_t = (p * 1.8 - e_idx * 0.25) % 1.0
            px = int(p1[0] + (p2[0] - p1[0]) * pulse_t)
            py = int(p1[1] + (p2[1] - p1[1]) * pulse_t)
            cv2.circle(img, (px, py), 12, (255, 255, 255, int(245 * alpha_env)), -1, cv2.LINE_AA)

        # Progressive node reveal
        for idx, (nx, ny) in enumerate(coords):
            rev = max(0.0, min(1.0, (p - idx * 0.14) / 0.2))
            if rev <= 0.01:
                continue
            na = int(245 * alpha_env * rev)
            nw, nh = 380, 115
            x1, y1, x2, y2 = nx - nw // 2, ny - nh // 2, nx + nw // 2, ny + nh // 2
            _draw_rounded_rect(img, (x1, y1), (x2, y2), (*card_bg, na), radius=24)
            cv2.rectangle(img, (x1, y1), (x2, y2), (*accent, na), 3, cv2.LINE_AA)
            cv2.putText(img, node_list[idx][:20], (x1 + 28, ny + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (*card_fg, na), 2, cv2.LINE_AA)

        frames.append(img)
        if i == mid:
            out_prev.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(out_prev), img[:, :, :3])

    _encode_rgba_mov(frames, fps, out_mov)


def render_motion_graphic_scene(
    preset: str,
    headline: str,
    items: List[str],
    style: str,
    duration: float,
    out_mov: Path,
    out_prev: Path,
) -> None:
    """Render fluted_steps, search_click, checklist_card, or stat_counter."""
    pal = STYLE_PALETTES.get(style, STYLE_PALETTES["spiral"])
    accent = pal["accent"]
    card_bg = pal["card_bg"]
    card_fg = pal["card_fg"]
    w, h, fps = 1080, 1920, 24
    n_frames = max(14, int(round(duration * fps)))
    frames: List[np.ndarray] = []
    mid = n_frames // 2

    if preset == "checklist_card":
        rows = (items or [headline])[:3]
        for i in range(n_frames):
            p = i / max(1, n_frames - 1)
            alpha_env = min(1.0, p / 0.14) * min(1.0, (1.0 - p) / 0.14)
            slide_x = int((1.0 - _ease_out(min(1.0, p / 0.24))) * -90)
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
    elif preset == "search_click":
        query = (headline or "where is the value")[:24]
        for i in range(n_frames):
            p = i / max(1, n_frames - 1)
            alpha_env = min(1.0, p / 0.12) * min(1.0, (1.0 - p) / 0.12)
            bg = _fluted_bg(w, h, pal["rib_dark"], pal["rib_light"], p)
            img = np.zeros((h, w, 4), dtype=np.uint8)
            img[:, :, :3] = bg
            img[:, :, 3] = int(248 * alpha_env)
            for r in [220, 320, 420, 520]:
                cv2.circle(img, (540, 920), int(r + 12 * math.sin(p * 4)), (*accent, int(90 * alpha_env)), 2, cv2.LINE_AA)
            clicked = p >= 0.62
            pw, ph = (730, 124) if 0.62 <= p <= 0.72 else (760, 130)
            px1, py1 = (w - pw) // 2, 920 - ph // 2
            _draw_rounded_rect(img, (px1, py1), (px1 + pw, py1 + ph), (245, 248, 245, int(248 * alpha_env)), radius=60)
            chars = max(1, int(len(query) * min(1.0, p / 0.55)))
            typed = query[:chars] + ("|" if (not clicked and (i // 5) % 2 == 0) else "")
            cv2.putText(img, typed, (px1 + 52, py1 + 80), cv2.FONT_HERSHEY_SIMPLEX, 1.15, (20, 24, 22, int(250 * alpha_env)), 3, cv2.LINE_AA)
            cur_t = _ease_out(min(1.0, p / 0.58))
            cx, cy = int(860 - 170 * cur_t), int(1180 - 210 * cur_t)
            arrow = np.array([[cx, cy], [cx, cy + 56], [cx + 16, cy + 44], [cx + 36, cy + 58], [cx + 44, cy + 48], [cx + 24, cy + 34], [cx + 42, cy + 28]], dtype=np.int32)
            cv2.fillPoly(img, [arrow], (255, 255, 255, int(250 * alpha_env)))
            cv2.polylines(img, [arrow], True, (*accent, int(250 * alpha_env)), 3, cv2.LINE_AA)
            frames.append(img)
            if i == mid:
                out_prev.parent.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(out_prev), img[:, :, :3])
    else:  # fluted_steps or stat_counter
        steps = (items or [headline])[:3]
        for i in range(n_frames):
            p = i / max(1, n_frames - 1)
            alpha_env = min(1.0, p / 0.12) * min(1.0, (1.0 - p) / 0.12)
            bg = _fluted_bg(w, h, pal["rib_dark"], pal["rib_light"], p)
            img = np.zeros((h, w, 4), dtype=np.uint8)
            img[:, :, :3] = bg
            img[:, :, 3] = int(248 * alpha_env)
            pts = [[x, int(960 + 280 * math.sin(((x - 80) / (w - 160)) * 2.1 * math.pi + p * 1.4) - 220 * (((x - 80) / (w - 160)) - 0.5))] for x in range(80, w - 80, 16)]
            cv2.polylines(img, [np.array(pts, dtype=np.int32)], False, (*accent, int(210 * alpha_env)), 6, cv2.LINE_AA)
            cv2.putText(img, headline.upper()[:28], (110, 360), cv2.FONT_HERSHEY_DUPLEX, 1.35, (255, 255, 255, int(245 * alpha_env)), 3, cv2.LINE_AA)
            for idx, text in enumerate(steps):
                appear_t = max(0.0, min(1.0, (p - idx * 0.16) / 0.22))
                if appear_t <= 0.01:
                    continue
                slide_y = int((1.0 - _ease_out(appear_t)) * 70)
                cx1, cy1 = 130 + (idx % 2) * 55, 520 + idx * 255 + slide_y
                ca = int(245 * alpha_env * appear_t)
                _draw_rounded_rect(img, (cx1, cy1), (cx1 + 760, cy1 + 195), (*card_bg, ca), radius=28)
                _draw_rounded_rect(img, (cx1 + 28, cy1 + 32), (cx1 + 118, cy1 + 104), (*accent, ca), radius=16)
                cv2.putText(img, f"0{idx + 1}", (cx1 + 44, cy1 + 82), cv2.FONT_HERSHEY_DUPLEX, 1.05, (15, 18, 15, ca), 2, cv2.LINE_AA)
                cv2.putText(img, text[:26], (cx1 + 148, cy1 + 84), cv2.FONT_HERSHEY_SIMPLEX, 1.05, (*card_fg, ca), 2, cv2.LINE_AA)
            frames.append(img)
            if i == mid:
                out_prev.parent.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(out_prev), img[:, :, :3])

    _encode_rgba_mov(frames, fps, out_mov)
