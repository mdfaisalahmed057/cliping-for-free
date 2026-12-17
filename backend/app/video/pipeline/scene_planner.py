"""Phase 3 & 5: AI Semantic Scene Planner and Visual Classifier.

Divides narration into meaningful semantic beats using word indices (never
LLM-invented timestamps), classifies each beat into `photography`, `diagram`,
or `motion_graphic`, and produces specific search queries, negative concepts,
and diagram/motion specifications.
"""
from __future__ import annotations

import logging
import re
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from .alignment import AlignedSegment, AlignedTranscript

logger = logging.getLogger(__name__)

VisualCategory = Literal["photography", "diagram", "motion_graphic"]
MotionPreset = Literal[
    "zoom_in",
    "zoom_out",
    "pan_horizontal",
    "pan_vertical",
    "diagram_reveal",
    "fluted_steps",
    "stat_counter",
    "search_click",
    "checklist_card",
]


class DiagramSpec(BaseModel):
    title: str = "System Flow"
    nodes: List[str] = Field(default_factory=list, max_length=5)
    edges: List[List[int]] = Field(default_factory=list)


class SemanticSceneBeat(BaseModel):
    word_start_idx: int = Field(ge=0)
    word_end_idx: int = Field(ge=0)
    spoken_text: str = ""
    entities: List[str] = Field(default_factory=list, max_length=5)
    action: str = ""
    concept: str = ""
    visual_category: VisualCategory = "motion_graphic"
    motion_preset: MotionPreset = "fluted_steps"
    intended_visual: str = ""
    search_queries: List[str] = Field(default_factory=list, max_length=4)
    negative_concepts: List[str] = Field(
        default_factory=lambda: ["quote meme", "text poster", "watermark", "blurry"]
    )
    diagram_spec: Optional[DiagramSpec] = None
    headline: str = ""
    items: List[str] = Field(default_factory=list, max_length=4)
    trigger_words: List[str] = Field(default_factory=list, max_length=3)
    sfx_kind: Literal["whoosh", "boom", "pop", "ding", "riser", "success"] = "whoosh"


class SemanticScenePlan(BaseModel):
    beats: List[SemanticSceneBeat] = Field(default_factory=list)


_DIAGRAM_RE = re.compile(
    r"\b(neural|network|architecture|pipeline|system|model|weights|neurons|connected|"
    r"disconnect|gap|algorithm|workflow|api|database|server|ai|wave|learn|pattern)\b",
    re.I,
)
_STAT_OR_STEP_RE = re.compile(
    r"\b(\d+%?|\d+\.\d+|first|second|third|step|steps|one|two|three|why|how|"
    r"compare|versus|vs|million|billion|percent|increase|drop|value|outcome)\b",
    re.I,
)
_PHOTO_RE = re.compile(
    r"\b(engineer|developer|junior|team|office|meeting|laptop|computer|code|coding|"
    r"sales|customer|product|company|startup|people|hire|person|building|city|desk)\b",
    re.I,
)


def _classify_segment(seg: AlignedSegment) -> VisualCategory:
    txt = seg.text
    if _DIAGRAM_RE.search(txt):
        return "diagram"
    if seg.numbers or _STAT_OR_STEP_RE.search(txt):
        return "motion_graphic"
    if _PHOTO_RE.search(txt):
        return "photography"
    return "motion_graphic"


def _build_queries_for_text(text: str, entities: List[str]) -> List[str]:
    lower = text.lower()
    queries: List[str] = []
    if re.search(r"\b(code|coding|engineer|developer|software)\b", lower):
        queries.append("software developer coding on laptop dark desk photography")
        queries.append("programmer typing code dual monitor office")
    if re.search(r"\b(sales|customer|relationship|hire|team|meeting)\b", lower):
        queries.append("startup team discussion modern office meeting")
        queries.append("business handshake client meeting office")
    if re.search(r"\b(silicon valley|startup|company|vc|money|revenue)\b", lower):
        queries.append("modern glass tech office building architecture")
        queries.append("startup founders working together whiteboard")
    if not queries:
        noun_words = [
            w for w in re.findall(r"[a-zA-Z]{4,}", text)
            if w.lower() not in {"this", "that", "with", "from", "your", "they", "have", "what", "when", "then", "really", "probably", "because"}
        ]
        if entities:
            queries.append(f"{' '.join(entities[:2])} photography")
        if noun_words:
            queries.append(f"{' '.join(noun_words[:3])} real world photography")
    return queries[:4] or ["modern workspace laptop photography"]


def _short_headline(text: str, max_words: int = 4) -> str:
    stop = {"this", "that", "with", "from", "your", "they", "have", "what", "when", "then", "really", "just", "very", "also"}
    words = [w for w in re.findall(r"[A-Za-z0-9%']+", text) if len(w) > 2 and w.lower() not in stop]
    if not words:
        words = re.findall(r"[A-Za-z0-9%']+", text)
    return " ".join(words[:max_words]).title() or "Key Concept"


def _deterministic_scene_plan(aligned: AlignedTranscript, style: str) -> SemanticScenePlan:
    """Group aligned segments into non-overlapping semantic beats anchored to word indices."""
    segs = aligned.segments
    if not segs:
        return SemanticScenePlan(
            beats=[
                SemanticSceneBeat(
                    word_start_idx=0,
                    word_end_idx=max(0, len(aligned.words) - 1),
                    spoken_text=aligned.full_text,
                    concept="Main Narration",
                    visual_category="motion_graphic",
                    motion_preset="fluted_steps",
                    headline="Key Takeaway",
                    items=[_short_headline(aligned.full_text, 3)],
                    sfx_kind="whoosh",
                )
            ]
        )

    # Merge tiny adjacent segments (< 2.2s) so transitions never feel frantic
    merged: List[AlignedSegment] = []
    for seg in segs:
        if merged and (merged[-1].end - merged[-1].start) < 2.2:
            prev = merged[-1]
            merged[-1] = AlignedSegment(
                text=f"{prev.text} {seg.text}".strip(),
                word_start_idx=prev.word_start_idx,
                word_end_idx=seg.word_end_idx,
                start=prev.start,
                end=seg.end,
                entities=list(dict.fromkeys(prev.entities + seg.entities)),
                numbers=prev.numbers + seg.numbers,
            )
        else:
            merged.append(seg)

    photo_presets: List[MotionPreset] = ["zoom_in", "pan_horizontal", "zoom_out", "pan_vertical"]
    beats: List[SemanticSceneBeat] = []

    for idx, seg in enumerate(merged):
        cat = _classify_segment(seg)
        headline = _short_headline(seg.text, 3)

        if cat == "diagram":
            nodes = [
                _short_headline(w, 2)
                for w in re.split(r",|\band\b|\bto\b|\bbetween\b", seg.text)
                if len(w.strip()) >= 5
            ][:4]
            if len(nodes) < 2:
                nodes = ["Input Signal", "Core Model", "Outcome"]
            edges = [[i, i + 1] for i in range(len(nodes) - 1)]
            beats.append(
                SemanticSceneBeat(
                    word_start_idx=seg.word_start_idx,
                    word_end_idx=seg.word_end_idx,
                    spoken_text=seg.text,
                    entities=seg.entities[:4],
                    action="connects / transforms",
                    concept=headline,
                    visual_category="diagram",
                    motion_preset="diagram_reveal",
                    intended_visual=f"Clean connected system diagram: {' -> '.join(nodes)}",
                    diagram_spec=DiagramSpec(title=headline, nodes=nodes, edges=edges),
                    headline=headline,
                    items=nodes,
                    sfx_kind="whoosh" if idx > 0 else "pop",
                )
            )
        elif cat == "photography":
            preset = photo_presets[idx % len(photo_presets)]
            queries = _build_queries_for_text(seg.text, seg.entities)
            beats.append(
                SemanticSceneBeat(
                    word_start_idx=seg.word_start_idx,
                    word_end_idx=seg.word_end_idx,
                    spoken_text=seg.text,
                    entities=seg.entities[:4],
                    action="real-world activity",
                    concept=headline,
                    visual_category="photography",
                    motion_preset=preset,
                    intended_visual=queries[0],
                    search_queries=queries,
                    headline=headline,
                    sfx_kind="boom" if idx == 0 else "pop",
                )
            )
        else:
            # motion_graphic
            if "?" in seg.text or re.search(r"\b(why|how|where)\b", seg.text, re.I):
                m_preset: MotionPreset = "search_click"
                sfx = "ding"
            elif seg.numbers:
                m_preset = "stat_counter"
                sfx = "boom"
            elif idx % 2 == 0:
                m_preset = "checklist_card"
                sfx = "pop"
            else:
                m_preset = "fluted_steps"
                sfx = "whoosh"

            clauses = [
                _short_headline(c, 3)
                for c in re.split(r"[,;]+", seg.text)
                if len(c.strip()) >= 6
            ][:3]
            if not clauses:
                clauses = [headline]

            beats.append(
                SemanticSceneBeat(
                    word_start_idx=seg.word_start_idx,
                    word_end_idx=seg.word_end_idx,
                    spoken_text=seg.text,
                    entities=seg.entities[:4],
                    action="explains concept",
                    concept=headline,
                    visual_category="motion_graphic",
                    motion_preset=m_preset,
                    intended_visual=f"{style} {m_preset}: {headline}",
                    headline=headline,
                    items=clauses,
                    sfx_kind=sfx,
                )
            )

    return SemanticScenePlan(beats=beats)


async def plan_semantic_scenes(
    aligned: AlignedTranscript,
    style: str = "spiral",
    use_llm: bool = True,
) -> SemanticScenePlan:
    """Plan narration-synced semantic visual beats using LLM (word indices) + deterministic fallback."""
    if not aligned.words or not use_llm:
        return _deterministic_scene_plan(aligned, style)

    try:
        from pydantic_ai import Agent
        from ..ai import _build_model_chain, get_config
        from ..runtime_settings import apply_settings_to_process_env

        cfg = get_config()
        apply_settings_to_process_env(cfg)
        model = _build_model_chain(cfg)

        indexed = aligned.indexed_prompt_text()
        max_idx = len(aligned.words) - 1
        prompt = (
            f"You are an AI video-generation architect planning '{style}' visuals for a {aligned.duration_seconds:.1f}s narration.\n"
            f"Below is the indexed narration ([0]word [1]word ... up to [{max_idx}]).\n"
            f"Divide the narration into contiguous, non-overlapping semantic visual beats covering [0..{max_idx}].\n"
            f"RULES:\n"
            f"1. NEVER invent timestamps. Output exact `word_start_idx` and `word_end_idx` from the indexed words.\n"
            f"2. Do not cut in the middle of a phrase; align boundaries to meaning changes.\n"
            f"3. Classify each beat's `visual_category`:\n"
            f"   - 'photography': real people, hardware, offices, products, physical actions (provide 2-4 concrete photo search_queries and negative_concepts=['quote meme', 'text poster', 'watermark']).\n"
            f"   - 'diagram': neural networks, software architecture, pipelines, connected systems, gaps (provide `diagram_spec` with `title`, `nodes`, `edges`).\n"
            f"   - 'motion_graphic': numbers/stats, step-by-step lists, comparisons, key questions (provide `headline` and `items`).\n"
            f"4. Choose an appropriate `motion_preset` and `sfx_kind`.\n\n"
            f"INDEXED NARRATION:\n{indexed[:4500]}"
        )
        import asyncio
        agent = Agent(model=model, output_type=SemanticScenePlan)
        res = await asyncio.wait_for(agent.run(prompt), timeout=20.0)
        if res.output and res.output.beats:
            # Sanitize word indices so they are strictly monotonic and valid
            cleaned: List[SemanticSceneBeat] = []
            cursor = 0
            for b in res.output.beats:
                ws = max(cursor, min(max_idx, b.word_start_idx))
                we = max(ws, min(max_idx, b.word_end_idx))
                b.word_start_idx = ws
                b.word_end_idx = we
                b.spoken_text = aligned.span_text(ws, we)
                cleaned.append(b)
                cursor = we + 1
                if cursor > max_idx:
                    break
            if cleaned:
                cleaned[-1].word_end_idx = max_idx
                cleaned[-1].spoken_text = aligned.span_text(cleaned[-1].word_start_idx, max_idx)
                return SemanticScenePlan(beats=cleaned)
    except Exception as exc:
        logger.info("Semantic scene planner LLM fallback (%s)", exc)

    return _deterministic_scene_plan(aligned, style)
