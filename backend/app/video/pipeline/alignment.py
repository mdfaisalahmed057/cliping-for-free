"""Phase 2: Audio-first alignment, word-level timestamps, and pause detection.

Uses the actual narration audio and existing transcript caches (AssemblyAI/Whisper
word timestamps) as the single source of truth for all scene timing. Never
estimates timestamps via an LLM.
"""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple


@dataclass
class WordSpan:
    index: int
    text: str
    start: float  # seconds, relative to clip start (0.0)
    end: float
    confidence: float = 1.0
    speaker: Optional[str] = None


@dataclass
class SpeechPause:
    start: float
    end: float
    duration: float
    after_word_index: int


@dataclass
class AlignedSegment:
    text: str
    word_start_idx: int
    word_end_idx: int
    start: float
    end: float
    entities: List[str] = field(default_factory=list)
    numbers: List[str] = field(default_factory=list)


@dataclass
class AlignedTranscript:
    duration_seconds: float
    full_text: str
    words: List[WordSpan]
    pauses: List[SpeechPause]
    segments: List[AlignedSegment]
    source: str  # "transcript_cache" | "silence_aligned" | "audio_probe"

    def indexed_prompt_text(self) -> str:
        """Render indexed words so an LLM can reference exact word indices."""
        return " ".join(f"[{w.index}]{w.text}" for w in self.words)

    def span_times(self, word_start_idx: int, word_end_idx: int) -> Tuple[float, float]:
        """Resolve inclusive word indices to authoritative audio timestamps."""
        if not self.words:
            return (0.0, self.duration_seconds)
        lo = max(0, min(len(self.words) - 1, word_start_idx))
        hi = max(lo, min(len(self.words) - 1, word_end_idx))
        return (round(self.words[lo].start, 3), round(self.words[hi].end, 3))

    def span_text(self, word_start_idx: int, word_end_idx: int) -> str:
        if not self.words:
            return self.full_text
        lo = max(0, min(len(self.words) - 1, word_start_idx))
        hi = max(lo, min(len(self.words) - 1, word_end_idx))
        return " ".join(w.text for w in self.words[lo : hi + 1])


def probe_media_duration(media_path: Path) -> float:
    """Measure exact audio/video duration in seconds using ffprobe."""
    if not media_path.is_file():
        return 0.0
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    try:
        val = float(res.stdout.strip())
        return max(0.0, val)
    except (TypeError, ValueError):
        return 0.0


def detect_speech_active_intervals(
    media_path: Path,
    duration: float,
    noise_db: str = "-35dB",
    min_silence: float = 0.30,
) -> List[Tuple[float, float]]:
    """Detect non-silent speech intervals in audio via FFmpeg silencedetect."""
    if not media_path.is_file() or duration <= 0.1:
        return [(0.0, max(0.5, duration))]

    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(media_path),
        "-af", f"silencedetect=noise={noise_db}:d={min_silence}",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    stderr = res.stderr or ""

    silences: List[Tuple[float, float]] = []
    cur_start: Optional[float] = None
    for line in stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m_start:
            cur_start = float(m_start.group(1))
        m_end = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m_end and cur_start is not None:
            silences.append((cur_start, float(m_end.group(1))))
            cur_start = None
    if cur_start is not None:
        silences.append((cur_start, duration))

    if not silences:
        return [(0.0, duration)]

    active: List[Tuple[float, float]] = []
    cursor = 0.0
    for s_start, s_end in sorted(silences):
        if s_start > cursor + 0.08:
            active.append((cursor, min(duration, s_start)))
        cursor = max(cursor, s_end)
    if duration > cursor + 0.08:
        active.append((cursor, duration))

    return active or [(0.0, duration)]


def _extract_pauses(words: List[WordSpan], min_gap: float = 0.35) -> List[SpeechPause]:
    pauses: List[SpeechPause] = []
    for i in range(len(words) - 1):
        gap = words[i + 1].start - words[i].end
        if gap >= min_gap:
            pauses.append(
                SpeechPause(
                    start=round(words[i].end, 3),
                    end=round(words[i + 1].start, 3),
                    duration=round(gap, 3),
                    after_word_index=words[i].index,
                )
            )
    return pauses


def _build_segments(words: List[WordSpan], pauses: List[SpeechPause]) -> List[AlignedSegment]:
    """Group words into sentence/pause-bounded segments with extracted entities & numbers."""
    if not words:
        return []
    pause_after = {p.after_word_index for p in pauses}
    segments: List[AlignedSegment] = []
    start_i = 0

    for i, w in enumerate(words):
        is_end_punct = bool(re.search(r"[.!?]$", w.text))
        is_pause = w.index in pause_after and (i - start_i) >= 3
        is_last = i == len(words) - 1
        if is_end_punct or is_pause or is_last:
            chunk = words[start_i : i + 1]
            text = " ".join(x.text for x in chunk)
            entities = list(
                dict.fromkeys(
                    re.findall(r"\b[A-Z][a-zA-Z0-9]{2,}\b", text)
                )
            )
            numbers = re.findall(r"\b\d+(?:[.,]\d+)?%?\b", text)
            segments.append(
                AlignedSegment(
                    text=text,
                    word_start_idx=chunk[0].index,
                    word_end_idx=chunk[-1].index,
                    start=chunk[0].start,
                    end=chunk[-1].end,
                    entities=entities,
                    numbers=numbers,
                )
            )
            start_i = i + 1
    return segments


def align_narration(
    media_path: Optional[Path],
    transcript_text: str,
    duration_seconds: float = 0.0,
    transcript_cache_path: Optional[Path] = None,
    clip_start_offset: float = 0.0,
    clip_end_offset: float = 0.0,
) -> AlignedTranscript:
    """Build an audio-authoritative AlignedTranscript for a clip or narration file.

    Priority:
    1. Real word-level timestamps from `transcript_cache_path` (AssemblyAI/Whisper)
       sliced to [clip_start_offset, clip_end_offset].
    2. Speech-interval alignment via FFmpeg `silencedetect` on `media_path`
       distributing spoken words across actual non-silent intervals.
    """
    probed = probe_media_duration(media_path) if media_path else 0.0
    duration = probed if probed > 0.2 else max(1.0, float(duration_seconds or 15.0))

    # 1. Try authoritative word-level cache from SourceVideo
    if transcript_cache_path and transcript_cache_path.is_file():
        try:
            payload = json.loads(transcript_cache_path.read_text(encoding="utf-8"))
            raw_words = payload.get("words") or []
            c_start_ms = max(0.0, clip_start_offset * 1000.0)
            c_end_ms = (
                clip_end_offset * 1000.0
                if clip_end_offset > clip_start_offset
                else (clip_start_offset + duration) * 1000.0
            )
            sliced: List[WordSpan] = []
            for item in raw_words:
                w_start = float(item.get("start", 0))
                w_end = float(item.get("end", w_start))
                if w_end >= c_start_ms - 150 and w_start <= c_end_ms + 150:
                    rel_s = max(0.0, (w_start - c_start_ms) / 1000.0)
                    rel_e = min(duration, max(rel_s + 0.04, (w_end - c_start_ms) / 1000.0))
                    txt = str(item.get("text", "")).strip()
                    if txt:
                        sliced.append(
                            WordSpan(
                                index=len(sliced),
                                text=txt,
                                start=round(rel_s, 3),
                                end=round(rel_e, 3),
                                confidence=float(item.get("confidence", 1.0)),
                                speaker=item.get("speaker"),
                            )
                        )
            if len(sliced) >= 4:
                pauses = _extract_pauses(sliced)
                segments = _build_segments(sliced, pauses)
                full = " ".join(w.text for w in sliced)
                return AlignedTranscript(
                    duration_seconds=round(duration, 3),
                    full_text=full,
                    words=sliced,
                    pauses=pauses,
                    segments=segments,
                    source="transcript_cache",
                )
        except Exception:
            pass

    # 2. Audio silence-interval alignment (maps words strictly onto speech-active windows)
    tokens = [t for t in (transcript_text or "").split() if t.strip()]
    if not tokens:
        tokens = ["Narration"]

    active_intervals = (
        detect_speech_active_intervals(media_path, duration)
        if media_path and media_path.is_file()
        else [(0.0, duration)]
    )
    total_speech_dur = max(0.5, sum(e - s for s, e in active_intervals))

    words: List[WordSpan] = []
    word_cursor = 0
    for iv_start, iv_end in active_intervals:
        iv_dur = iv_end - iv_start
        share = max(1, round((iv_dur / total_speech_dur) * len(tokens)))
        if iv_start == active_intervals[-1][0]:
            chunk_tokens = tokens[word_cursor:]
        else:
            chunk_tokens = tokens[word_cursor : word_cursor + share]
        if not chunk_tokens:
            continue
        step = iv_dur / len(chunk_tokens)
        for j, tok in enumerate(chunk_tokens):
            ws = iv_start + j * step
            we = ws + max(0.05, step * 0.92)
            words.append(
                WordSpan(
                    index=len(words),
                    text=tok,
                    start=round(ws, 3),
                    end=round(min(duration, we), 3),
                )
            )
        word_cursor += len(chunk_tokens)
        if word_cursor >= len(tokens):
            break

    # Append any trailing tokens if rounding left any
    while word_cursor < len(tokens) and words:
        last_w = words[-1]
        words.append(
            WordSpan(
                index=len(words),
                text=tokens[word_cursor],
                start=last_w.end,
                end=round(min(duration, last_w.end + 0.15), 3),
            )
        )
        word_cursor += 1

    pauses = _extract_pauses(words)
    segments = _build_segments(words, pauses)
    return AlignedTranscript(
        duration_seconds=round(duration, 3),
        full_text=" ".join(w.text for w in words),
        words=words,
        pauses=pauses,
        segments=segments,
        source="silence_aligned",
    )
