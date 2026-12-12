"""Phase 7: Centralized Timeline Engine for narration-synchronized scenes."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .alignment import AlignedTranscript
from .motion import render_diagram_scene, render_motion_graphic_scene, render_photo_scene
from .retrieval import retrieve_best_photo
from .scene_planner import SemanticScenePlan


@dataclass
class TimelineScene:
    scene_id: str
    narration_text: str
    word_start_idx: int
    word_end_idx: int
    start_seconds: float
    end_seconds: float
    asset_path: Path
    preview_path: Path
    asset_filename: str
    preview_filename: str
    asset_source: str  # "pinterest" | "generated_diagram" | "generated_motion_graphic"
    relevance_score: float
    visual_category: str  # "photography" | "diagram" | "motion_graphic"
    motion_preset: str
    animation_params: Dict[str, Any] = field(default_factory=dict)
    transition: str = "fade"
    sfx_kind: str = "whoosh"
    label: str = ""


@dataclass
class Timeline:
    duration_seconds: float
    alignment_source: str
    style: str
    scenes: List[TimelineScene] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "duration_seconds": self.duration_seconds,
            "alignment_source": self.alignment_source,
            "style": self.style,
            "scenes": [
                {
                    "scene_id": s.scene_id,
                    "narration_text": s.narration_text,
                    "word_start_idx": s.word_start_idx,
                    "word_end_idx": s.word_end_idx,
                    "start_seconds": s.start_seconds,
                    "end_seconds": s.end_seconds,
                    "asset_source": s.asset_source,
                    "relevance_score": s.relevance_score,
                    "visual_category": s.visual_category,
                    "motion_preset": s.motion_preset,
                    "transition": s.transition,
                    "sfx_kind": s.sfx_kind,
                    "label": s.label,
                }
                for s in self.scenes
            ],
        }


def build_synchronized_timeline(
    aligned: AlignedTranscript,
    plan: SemanticScenePlan,
    style: str,
    out_dir: Path,
    min_relevance_threshold: float = 0.55,
    enable_photo_retrieval: bool = True,
) -> Timeline:
    """Resolve word indices -> audio timestamps, retrieve/validate assets, and render overlays."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pin_cache = out_dir.parent / "pinterest_cache"
    used_hashes: Set[str] = set()
    scenes: List[TimelineScene] = []
    prev_end = 0.0

    for beat in plan.beats:
        raw_s, raw_e = aligned.span_times(beat.word_start_idx, beat.word_end_idx)
        start_t = round(max(prev_end, raw_s), 2)
        end_t = round(min(aligned.duration_seconds, max(start_t + 1.2, raw_e)), 2)
        if end_t - start_t < 1.2 or start_t >= aligned.duration_seconds - 0.3:
            continue

        # Cap overlay duration to keep pacing crisp (1.5s - 4.0s) while anchored at exact speech start
        overlay_end = round(min(end_t, start_t + 3.6), 2)
        dur = overlay_end - start_t

        uid = uuid.uuid4().hex[:6]
        mov_name = f"tl_{style}_{uid}.mov"
        prev_name = f"tl_{style}_{uid}_prev.png"
        mov_path = out_dir / mov_name
        prev_path = out_dir / prev_name

        category = beat.visual_category
        preset = beat.motion_preset
        asset_source = f"generated_{category}"
        relevance = 0.90

        if category == "photography" and enable_photo_retrieval and beat.search_queries:
            cand = retrieve_best_photo(
                queries=beat.search_queries,
                negative_concepts=beat.negative_concepts,
                cache_dir=pin_cache,
                used_hashes=used_hashes,
                min_relevance_threshold=min_relevance_threshold,
            )
            if cand is not None:
                render_photo_scene(
                    photo_path=cand.path,
                    label=beat.headline or beat.concept,
                    motion_preset=preset,
                    style=style,
                    duration=dur,
                    out_mov=mov_path,
                    out_prev=prev_path,
                )
                asset_source = cand.source
                relevance = cand.relevance_score
            else:
                # Reject unrelated photos -> fall back to clean diagram or motion graphic
                category = "motion_graphic"
                preset = "fluted_steps"
                asset_source = "generated_motion_graphic"
                relevance = 0.85

        if category == "diagram":
            spec = beat.diagram_spec
            render_diagram_scene(
                title=(spec.title if spec else beat.headline) or "Architecture",
                nodes=(spec.nodes if spec and spec.nodes else beat.items) or ["Input", "Process", "Output"],
                edges=(spec.edges if spec else []),
                style=style,
                duration=dur,
                out_mov=mov_path,
                out_prev=prev_path,
            )
        elif category == "motion_graphic" and not mov_path.is_file():
            render_motion_graphic_scene(
                preset=preset,
                headline=beat.headline or beat.concept or "Key Insight",
                items=beat.items or [beat.headline or "Takeaway"],
                style=style,
                duration=dur,
                out_mov=mov_path,
                out_prev=prev_path,
            )

        scenes.append(
            TimelineScene(
                scene_id=uuid.uuid4().hex[:8],
                narration_text=beat.spoken_text or aligned.span_text(beat.word_start_idx, beat.word_end_idx),
                word_start_idx=beat.word_start_idx,
                word_end_idx=beat.word_end_idx,
                start_seconds=start_t,
                end_seconds=overlay_end,
                asset_path=mov_path,
                preview_path=prev_path,
                asset_filename=mov_name,
                preview_filename=prev_name,
                asset_source=asset_source,
                relevance_score=relevance,
                visual_category=category,
                motion_preset=preset,
                animation_params={"duration": dur, "style": style},
                transition="fade",
                sfx_kind=beat.sfx_kind,
                label=beat.headline or beat.concept or category.title(),
            )
        )
        prev_end = overlay_end

    return Timeline(
        duration_seconds=aligned.duration_seconds,
        alignment_source=aligned.source,
        style=style,
        scenes=scenes,
    )
