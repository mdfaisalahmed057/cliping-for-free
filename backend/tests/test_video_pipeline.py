"""Automated tests for the narration-aware AI video generation pipeline."""
from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.video.editor_render import EditorRenderOptions, VisualCue, render_edited_clip
from app.video.pipeline.alignment import align_narration, probe_media_duration
from app.video.pipeline.qa import evaluate_timeline_and_render
from app.video.pipeline.retrieval import _estimate_text_meme_penalty, _score_candidate
from app.video.pipeline.scene_planner import _deterministic_scene_plan, plan_semantic_scenes
from app.video.pipeline.timeline import build_synchronized_timeline

requires_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg is not installed or not on PATH"
)


def test_alignment_from_real_transcript_cache():
    cache_file = Path(__file__).resolve().parent.parent / "temp" / "n1gXOdLLTz4.transcript_cache.json"
    if not cache_file.is_file():
        pytest.skip("Sample transcript cache not present")

    aligned = align_narration(
        media_path=None,
        transcript_text="",
        duration_seconds=32.0,
        transcript_cache_path=cache_file,
        clip_start_offset=0.0,
        clip_end_offset=32.0,
    )
    assert aligned.source == "transcript_cache"
    assert len(aligned.words) > 20
    assert aligned.words[0].start < 1.0
    assert aligned.words[-1].end <= 32.0
    s, e = aligned.span_times(0, 5)
    assert 0.0 <= s < e <= 32.0


@requires_ffmpeg
def test_alignment_silence_detection(tmp_path: Path):
    wav = tmp_path / "speech_with_gap.wav"
    # 2s tone, 1.5s silence, 2s tone
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=2",
            "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=1.5",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[a]",
            "-map", "[a]", str(wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    aligned = align_narration(
        media_path=wav,
        transcript_text="First part speaks here. Second part resumes now.",
        duration_seconds=5.5,
    )
    assert aligned.source == "silence_aligned"
    assert len(aligned.pauses) >= 1
    assert any(p.duration >= 1.0 for p in aligned.pauses)


def test_semantic_classifier_categories():
    aligned = align_narration(
        media_path=None,
        transcript_text=(
            "Neural networks learn patterns by adjusting weights between connected neurons. "
            "Software engineers coding on laptops build real products. "
            "Why did 85% of startups miss revenue targets?"
        ),
        duration_seconds=18.0,
    )
    plan = _deterministic_scene_plan(aligned, "spiral")
    cats = [b.visual_category for b in plan.beats]
    assert "diagram" in cats
    assert "photography" in cats
    assert "motion_graphic" in cats
    # Word indices strictly monotonic and bounded
    for b in plan.beats:
        assert 0 <= b.word_start_idx <= b.word_end_idx < len(aligned.words)


def test_meme_rejection_and_duplicate_penalty(tmp_path: Path):
    # Create a synthetic flat-background quote meme
    meme_path = tmp_path / "quote_meme.jpg"
    meme = np.full((600, 600, 3), (245, 245, 245), dtype=np.uint8)
    cv2.putText(meme, "WISE QUOTE", (90, 310), cv2.FONT_HERSHEY_DUPLEX, 2.0, (15, 15, 15), 5)
    cv2.imwrite(str(meme_path), meme)

    penalty = _estimate_text_meme_penalty(meme)
    assert penalty >= 0.40

    used = set()
    cand = _score_candidate(meme_path, "software engineer coding", ["quote meme"], used)
    assert cand is not None
    assert cand.rejected_reason == "quote_meme_or_text_poster"

    # Rich textured photo should pass and get penalized if duplicated
    photo_path = tmp_path / "real_photo.jpg"
    rng = np.random.default_rng(42)
    photo = rng.integers(20, 235, (600, 900, 3), dtype=np.uint8)
    cv2.circle(photo, (450, 300), 140, (30, 180, 90), -1)
    cv2.imwrite(str(photo_path), photo)

    c1 = _score_candidate(photo_path, "software engineer coding laptop", ["quote meme"], used)
    assert c1 is not None and c1.rejected_reason is None and c1.relevance_score >= 0.55
    used.add(c1.phash)
    c2 = _score_candidate(photo_path, "software engineer coding laptop", ["quote meme"], used)
    assert c2 is not None and c2.relevance_score < c1.relevance_score


@requires_ffmpeg
def test_end_to_end_timeline_render_and_qa(tmp_path: Path):
    src_vid = tmp_path / "narration_clip.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=#181818:s=1080x1920:d=10",
            "-f", "lavfi", "-i", "sine=frequency=330:duration=10",
            "-c:v", "libx264", "-c:a", "aac", str(src_vid),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    aligned = align_narration(
        media_path=src_vid,
        transcript_text=(
            "Neural networks connect inputs to outputs through weighted layers. "
            "Why do 80% of prototypes fail in production?"
        ),
        duration_seconds=10.0,
    )
    plan = asyncio.run(plan_semantic_scenes(aligned, "spiral"))
    timeline = build_synchronized_timeline(
        aligned=aligned,
        plan=plan,
        style="spiral",
        out_dir=tmp_path / "gen",
        enable_photo_retrieval=False,  # Offline deterministic test
    )
    assert len(timeline.scenes) >= 1

    out_mp4 = tmp_path / "final_rendered.mp4"
    opts = EditorRenderOptions(
        visual_cues=[
            VisualCue(path=sc.asset_path, start_seconds=sc.start_seconds, end_seconds=sc.end_seconds)
            for sc in timeline.scenes
        ]
    )
    render_edited_clip(src_vid, out_mp4, aligned.duration_seconds, opts)
    assert out_mp4.is_file()
    assert abs(probe_media_duration(out_mp4) - aligned.duration_seconds) <= 0.4

    qa = evaluate_timeline_and_render(timeline, out_mp4, report_dir=tmp_path / "qa")
    assert qa.passed, f"QA issues: {qa.issues}"
    assert qa.blank_frames_detected == 0
    assert (tmp_path / "qa" / "storyboard.md").is_file()
    assert (tmp_path / "qa" / "storyboard_contact_sheet.png").is_file()
