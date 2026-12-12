"""Phase 9: Visual Quality Assurance, Storyboard Contact Sheet & Debug Reporting."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from .alignment import probe_media_duration
from .timeline import Timeline


@dataclass
class QAReport:
    passed: bool
    issues: List[str] = field(default_factory=list)
    duration_delta_seconds: float = 0.0
    blank_frames_detected: int = 0
    markdown_table: str = ""
    contact_sheet_path: Optional[Path] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "issues": self.issues,
            "duration_delta_seconds": self.duration_delta_seconds,
            "blank_frames_detected": self.blank_frames_detected,
            "markdown_table": self.markdown_table,
            "contact_sheet": str(self.contact_sheet_path) if self.contact_sheet_path else None,
        }


def _check_blank_frames(video_path: Path, sample_times: List[float]) -> int:
    if not video_path.is_file():
        return 0
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return 0
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    blanks = 0
    for t in sample_times:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, frame = cap.read()
        if not ok or frame is None or float(frame.std()) < 3.0:
            blanks += 1
    cap.release()
    return blanks


def build_storyboard_contact_sheet(
    timeline: Timeline,
    out_path: Path,
) -> Optional[Path]:
    """Generate a horizontal contact sheet PNG of all scene previews with timestamps."""
    thumbs: List[np.ndarray] = []
    tw, th = 270, 480
    for idx, sc in enumerate(timeline.scenes):
        if sc.preview_path.is_file():
            img = cv2.imread(str(sc.preview_path))
        else:
            img = None
        if img is None:
            img = np.full((th, tw, 3), (20, 24, 22), dtype=np.uint8)
        else:
            img = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)

        cv2.rectangle(img, (0, th - 85), (tw, th), (10, 12, 11), -1)
        cv2.putText(
            img,
            f"S{idx + 1} {sc.start_seconds:.1f}-{sc.end_seconds:.1f}s",
            (10, th - 55),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (52, 211, 153),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            img,
            f"{sc.visual_category} ({sc.relevance_score:.2f})",
            (10, th - 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.44,
            (240, 240, 240),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            img,
            sc.label[:26],
            (10, th - 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.44,
            (180, 185, 180),
            1,
            cv2.LINE_AA,
        )
        thumbs.append(img)

    if not thumbs:
        return None
    sheet = np.hstack(thumbs)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), sheet)
    return out_path


def evaluate_timeline_and_render(
    timeline: Timeline,
    rendered_video_path: Optional[Path] = None,
    report_dir: Optional[Path] = None,
    min_relevance_threshold: float = 0.55,
) -> QAReport:
    """Validate scene synchronization, asset integrity, relevance, and rendered duration."""
    issues: List[str] = []

    if not timeline.scenes:
        issues.append("No visual scenes were generated for the timeline.")

    prev_asset = None
    for idx, sc in enumerate(timeline.scenes):
        if not sc.asset_path.is_file():
            issues.append(f"Scene {idx + 1} missing asset file: {sc.asset_filename}")
        if sc.end_seconds - sc.start_seconds < 1.0:
            issues.append(f"Scene {idx + 1} duration too short ({sc.end_seconds - sc.start_seconds:.2f}s)")
        if sc.relevance_score < min_relevance_threshold:
            issues.append(f"Scene {idx + 1} below relevance threshold ({sc.relevance_score:.2f})")
        if prev_asset is not None and sc.asset_filename == prev_asset:
            issues.append(f"Scene {idx + 1} repeats previous scene asset")
        prev_asset = sc.asset_filename

    delta = 0.0
    blanks = 0
    if rendered_video_path and rendered_video_path.is_file():
        actual_dur = probe_media_duration(rendered_video_path)
        delta = round(abs(actual_dur - timeline.duration_seconds), 3)
        if delta > 0.6:
            issues.append(
                f"Rendered duration ({actual_dur:.2f}s) diverges from narration ({timeline.duration_seconds:.2f}s)"
            )
        sample_ts = [min(actual_dur - 0.1, (sc.start_seconds + sc.end_seconds) / 2.0) for sc in timeline.scenes]
        blanks = _check_blank_frames(rendered_video_path, sample_ts)
        if blanks > 0:
            issues.append(f"Detected {blanks} blank/black frames in rendered video")

    rows = [
        "| Scene | Timestamp | Spoken content | Selected asset | Relevance | Animation |",
        "| :--- | :--- | :--- | :--- | :---: | :--- |",
    ]
    for idx, sc in enumerate(timeline.scenes):
        snippet = sc.narration_text.replace("|", "/").strip()[:48]
        rows.append(
            f"| {idx + 1} | {sc.start_seconds:.2f}s - {sc.end_seconds:.2f}s | "
            f"{snippet} | {sc.asset_source} ({sc.visual_category}) | "
            f"{sc.relevance_score:.2f} | {sc.motion_preset} |"
        )
    md_table = "\n".join(rows)

    sheet_path: Optional[Path] = None
    if report_dir:
        report_dir.mkdir(parents=True, exist_ok=True)
        sheet_path = build_storyboard_contact_sheet(timeline, report_dir / "storyboard_contact_sheet.png")
        (report_dir / "qa_report.json").write_text(
            json.dumps(
                {
                    "passed": len(issues) == 0,
                    "issues": issues,
                    "timeline": timeline.to_dict(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        (report_dir / "storyboard.md").write_text(md_table, encoding="utf-8")

    return QAReport(
        passed=len(issues) == 0,
        issues=issues,
        duration_delta_seconds=delta,
        blank_frames_detected=blanks,
        markdown_table=md_table,
        contact_sheet_path=sheet_path,
    )
