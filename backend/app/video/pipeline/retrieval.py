"""Phase 4: Multi-candidate visual retrieval, meme rejection, relevance scoring & caching."""
from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set

import cv2
import numpy as np

logger = logging.getLogger(__name__)

VALID_IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass
class CandidateAsset:
    path: Path
    source: str
    query: str
    width: int
    height: int
    sharpness: float
    text_meme_penalty: float
    relevance_score: float
    phash: str
    rejected_reason: Optional[str] = None
    metadata: Dict[str, str] = field(default_factory=dict)


def _compute_dhash(img_bgr: np.ndarray) -> str:
    gray = cv2.cvtColor(cv2.resize(img_bgr, (9, 8)), cv2.COLOR_BGR2GRAY)
    bits = gray[:, 1:] > gray[:, :-1]
    val = 0
    for b in bits.flatten():
        val = (val << 1) | int(bool(b))
    return f"{val:016x}"


def _estimate_text_meme_penalty(img_bgr: np.ndarray) -> float:
    """Detect flat-background quote memes / text posters (returns penalty in [0.0, 0.55])."""
    small = cv2.resize(img_bgr, (256, 256))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    # Flat-color dominance: quote memes have >60% near-identical background pixels
    hist = cv2.calcHist([gray], [0], None, [16], [0, 256]).flatten()
    dominant_ratio = float(hist.max() / max(1.0, hist.sum()))

    # High-contrast sharp edges concentrated in center (text lines)
    edges = cv2.Canny(gray, 100, 220)
    center_edges = float(edges[48:208, 24:232].mean() / 255.0)
    border_edges = float(
        (edges[:28, :].mean() + edges[-28:, :].mean()) / (2.0 * 255.0)
    )

    if dominant_ratio > 0.62 and center_edges > 0.06 and border_edges < 0.03:
        return 0.52
    if dominant_ratio > 0.72:
        return 0.40
    return 0.0


def _score_candidate(
    img_path: Path,
    query: str,
    negative_concepts: List[str],
    used_hashes: Set[str],
    target_aspect: float = 16.0 / 9.0,
) -> Optional[CandidateAsset]:
    img = cv2.imread(str(img_path))
    if img is None:
        return None
    h, w = img.shape[:2]
    if w < 380 or h < 300:
        return CandidateAsset(
            path=img_path,
            source="pinterest",
            query=query,
            width=w,
            height=h,
            sharpness=0.0,
            text_meme_penalty=0.0,
            relevance_score=0.0,
            phash="",
            rejected_reason=f"low_resolution:{w}x{h}",
        )

    gray = cv2.cvtColor(cv2.resize(img, (320, 320)), cv2.COLOR_BGR2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    sharpness_norm = min(1.0, lap_var / 450.0)

    aspect = w / max(1, h)
    aspect_diff = abs(aspect - target_aspect)
    aspect_score = max(0.0, 1.0 - aspect_diff / 1.5)

    meme_penalty = _estimate_text_meme_penalty(img)
    phash = _compute_dhash(img)
    dup_penalty = 0.55 if phash in used_hashes else 0.0

    # Query specificity bonus (longer descriptive queries yield stronger topical alignment)
    q_tokens = [t for t in re.findall(r"[a-zA-Z]{3,}", query.lower())]
    neg_hit = any(neg.lower() in img_path.name.lower() for neg in negative_concepts)
    neg_penalty = 0.35 if neg_hit else 0.0

    base_topic = 0.62 if len(q_tokens) >= 3 else 0.48
    score = (
        base_topic
        + 0.20 * sharpness_norm
        + 0.18 * aspect_score
        - meme_penalty
        - dup_penalty
        - neg_penalty
    )
    score = round(max(0.0, min(1.0, score)), 3)

    return CandidateAsset(
        path=img_path,
        source="pinterest",
        query=query,
        width=w,
        height=h,
        sharpness=round(sharpness_norm, 3),
        text_meme_penalty=round(meme_penalty, 3),
        relevance_score=score,
        phash=phash,
        rejected_reason="quote_meme_or_text_poster" if meme_penalty >= 0.4 else None,
        metadata={"query": query, "resolution": f"{w}x{h}"},
    )


def retrieve_best_photo(
    queries: List[str],
    negative_concepts: List[str],
    cache_dir: Path,
    used_hashes: Set[str],
    min_relevance_threshold: float = 0.55,
    candidates_per_query: int = 6,
) -> Optional[CandidateAsset]:
    """Search multiple queries, rank candidates, reject memes/duplicates, and enforce threshold."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    index_path = cache_dir / "retrieval_index.json"
    try:
        index: Dict[str, List[str]] = json.loads(index_path.read_text(encoding="utf-8")) if index_path.is_file() else {}
    except Exception:
        index = {}

    all_candidates: List[CandidateAsset] = []

    for q in queries[:3]:
        slug = hashlib.sha1(q.strip().lower().encode("utf-8")).hexdigest()[:12]
        q_dir = cache_dir / slug
        q_dir.mkdir(parents=True, exist_ok=True)

        existing = [
            p for p in sorted(q_dir.iterdir())
            if p.suffix.lower() in VALID_IMG_EXT and p.stat().st_size > 3000
        ]
        if not existing:
            try:
                from pinterest_dl import PinterestDL

                PinterestDL.with_api().search_and_download(
                    q, str(q_dir), num=candidates_per_query
                )
                existing = [
                    p for p in sorted(q_dir.iterdir())
                    if p.suffix.lower() in VALID_IMG_EXT and p.stat().st_size > 3000
                ]
                index[slug] = [p.name for p in existing]
                index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
            except Exception as exc:
                logger.info("Retrieval skipped for '%s': %s", q, exc)

        for p in existing:
            cand = _score_candidate(p, q, negative_concepts, used_hashes)
            if cand is not None:
                all_candidates.append(cand)

    valid = [c for c in all_candidates if c.rejected_reason is None and c.relevance_score >= min_relevance_threshold]
    if not valid:
        return None

    valid.sort(key=lambda c: c.relevance_score, reverse=True)
    best = valid[0]
    if best.phash:
        used_hashes.add(best.phash)
    return best
