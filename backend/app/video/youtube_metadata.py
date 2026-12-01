"""Viral-style YouTube metadata generated from each rendered clip's transcript."""
from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from . import ai as _ai
from .config import get_config
from .runtime_settings import apply_settings_to_process_env

logger = logging.getLogger(__name__)


class YouTubeMetadata(BaseModel):
    title: str = Field(max_length=100)
    description: str = Field(max_length=5000)
    tags: list[str] = Field(default_factory=list, max_length=30)


def _fallback(clip: dict[str, Any], summary: str, key_topics: list[str]) -> YouTubeMetadata:
    text = str(clip.get("text") or "").strip()
    title = str(clip.get("hook_title") or text[:80] or "Viral clip").strip()[:100]
    reasoning = str(clip.get("reasoning") or "").strip()
    description = "\n\n".join(part for part in (reasoning, summary, text[:600]) if part)[:5000]
    tags = [tag.strip().lstrip("#") for tag in key_topics if str(tag).strip()][:12]
    for tag in ("shorts", "viral", "fyp"):
        if tag not in tags:
            tags.append(tag)
    return YouTubeMetadata(title=title, description=description, tags=tags[:30])


def _prompt(clip: dict[str, Any], summary: str, key_topics: list[str]) -> str:
    return (
        "Write YouTube Shorts metadata for one clip. Use the hook and spoken words below.\n"
        "Title: 45-80 characters, curiosity or tension, no clickbait lies, no ALL CAPS.\n"
        "Description: 2-4 short paragraphs. First line is a hook, then context, then a call to action. "
        "End with 3-5 relevant hashtags on their own line.\n"
        "Tags: 8-15 short comma-friendly keywords, most relevant first, no '#'.\n\n"
        f"Hook: {clip.get('hook_title') or ''}\n"
        f"Why this clip was chosen: {clip.get('reasoning') or ''}\n"
        f"Hook type: {clip.get('hook_type') or ''}\n"
        f"Summary: {summary}\n"
        f"Key topics: {', '.join(key_topics)}\n"
        f"Spoken words: {str(clip.get('text') or '')[:1500]}\n"
    )


async def generate_youtube_metadata(
    clip: dict[str, Any], *, summary: str = "", key_topics: list[str] | None = None
) -> YouTubeMetadata:
    """Return upload metadata; a failed model call falls back to the clip's own analysis."""
    topics = list(key_topics or [])
    try:
        runtime_config = get_config()
        apply_settings_to_process_env(runtime_config.as_runtime_settings())
        agent = Agent(
            _ai._build_model_chain(runtime_config),
            output_type=YouTubeMetadata,
            system_prompt="You write concise YouTube Shorts metadata. Return only the requested structured output.",
            retries=2,
        )
        result = await _ai._run_transcript_analysis(agent, _prompt(clip, summary, topics))
        generated: YouTubeMetadata = result.output
        generated.title = generated.title.strip()[:100] or "Viral clip"
        generated.description = generated.description.strip()[:5000]
        generated.tags = [tag.strip().lstrip("#") for tag in generated.tags if tag.strip()][:30]
        if not generated.description:
            raise ValueError("empty description")
        return generated
    except Exception as exc:  # noqa: BLE001 - metadata must never block a render
        logger.warning("youtube_metadata_failed (%s); using clip analysis", type(exc).__name__)
        return _fallback(clip, summary, topics)
