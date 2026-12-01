"""LLM-picked sound effects and music bed for one clip (``MEME_SFX``).

Unlike ``meme_sfx.py`` (generic beat kinds), this reads the transcript lines and lets the model choose *why* a
moment deserves a sound, which sound family fits, which of the installed pack files to use, and which music bed
matches the clip. Code still owns timing and all caps, and a failed or unavailable model falls back to the beat
planner so a clip never loses its sounds.
"""
from __future__ import annotations

import logging
from typing import Optional, Sequence

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from .. import ai as _ai
from ..config import get_config
from ..runtime_settings import apply_settings_to_process_env
from . import assets
from .contracts import EditBeats, MusicBed, SfxCue, SoundId, Mood
from .env import meme_music_duck_db, meme_music_gain_db
from .meme_sfx import plan_meme_sfx
from .resolver import QUIET_HEAD, QUIET_TAIL, SFX_TRIM_DB

logger = logging.getLogger(__name__)

SOUND_CHOICES = {
    "record_scratch": "a 'bruh', 'nope', 'awkward pause' or 'say what?' reaction to something dumb, awkward or absurd",
    "boom": "a shock, reveal, plot twist, huge claim or meme-worthy punchline landing",
    "cash_register": "money, price, salary, profit or a winning number being said",
    "impact": "a hard hit on a strong statistic, insult, verdict or decisive statement",
    "whoosh": "the opening hook, a quick transition, something suddenly appearing or leaving",
    "riser": "a build-up just before the reveal or answer, or rising tension",
    "pop": "a small button-like accent on a short, punchy word or a notification/beep moment",
    "slap": "a hard comedic hit on a blunt or shocking one-liner",
    "stamp": "an error, a wrong answer, a verdict or 'caught / spotted' moment",
    "glitch": "a technical failure, broken image or something going wrong on screen",
    "tape_stop": "a sudden stop, freeze or 'wait, what?' reaction",
    "ticker": "counting, a list, repeated ticks or tense anticipation",
}
MAX_PICKS = 3
MIN_GAP = 2.5


class MemePick(BaseModel):
    at: float = Field(description="Clip second of the exact word that gets the sound")
    sound: SoundId = Field(description="The sound family that fits this moment")
    file: str = Field(default="", description="Exact installed file id from that family, or '' for any")
    why: str = Field(default="", max_length=80, description="A few words on why this moment fits")


class MemePlanLLM(BaseModel):
    picks: list[MemePick] = Field(default_factory=list, max_length=MAX_PICKS)
    music_mood: Mood = Field(default="hype", description="Mood that matches the clip overall")
    music_bed: str = Field(default="", max_length=80, description="Exact installed music bed id, or '' for any of that mood")


class MemeSelection(BaseModel):
    cues: tuple[SfxCue, ...] = ()
    music: Optional[MusicBed] = None


def _build_prompt(lines: Sequence[dict], duration: float, max_cues: int) -> str:
    lib = assets.load_library()
    sounds = []
    for sound, why in SOUND_CHOICES.items():
        ids = [f.id for f in assets.usable_drop_ins(lib.sfx.get(sound))]
        sounds.append(f"- {sound}: {why}" + (f" Files: {', '.join(ids)}" if ids else ""))
    music = []
    for mood, files in lib.music.items():
        usable = assets.usable_drop_ins(files)
        if usable:
            music.append(f"- {mood}: {', '.join(f.id for f in usable)}")
    transcript = "\n".join(
        f"[{float(line.get('start', 0)):.2f}s] {line.get('text', '')}" for line in lines if line.get("text", "").strip()
    )
    return (
        "You are a short-form video sound editor. Pick the few moments in this clip that deserve a sound effect, "
        f"and the music mood for the whole clip. The clip is {duration:.1f} seconds long.\n\n"
        "Sound families (pick the one whose description matches what is actually said):\n"
        + "\n".join(sounds)
        + "\n\nMusic beds available on this machine:\n" + ("\n".join(music) or "- none installed")
        + "\n\nRules:\n"
        f"- At most {max_cues} sounds. Only pick a moment that really benefits from one; fewer is fine.\n"
        f"- `at` must be the clip second of the word, in [{QUIET_HEAD:.2f}, {duration - QUIET_TAIL:.2f}].\n"
        f"- Sounds must be at least {MIN_GAP:.1f} seconds apart.\n"
        "- Use an exact `file` id from the family when one clearly matches the moment; otherwise leave it ''. "
        "Never invent an id.\n"
        "- Pick one `music_bed` id from the list, or '' to let the app choose from that mood.\n\n"
        f"Transcript lines:\n{transcript}\n"
    )


def _seed_for_file(sound: str, file_id: str, variant: int, seed: int) -> int:
    """Pick a cue seed whose ``seed % len(drops)`` selects the LLM's file, mirroring ``mix_sfx_file``.

    A seed that cannot select that file (unknown id, or no drop-ins) is left unchanged and the mixer chooses.
    """
    if not file_id:
        return seed
    drops = assets.usable_drop_ins(assets.load_library().sfx.get(sound))
    if not drops:
        return seed
    index = assets.load_index()
    files = index.sfx.get(sound) or ()
    builtin = files[variant] if 0 <= variant < len(files) else (files[0] if files else None)
    if sound in assets.LENGTH_MATCHED_SOUNDS and builtin is not None:
        drops = assets.length_matched(drops, index.sfx_duration[builtin])
    for position, drop in enumerate(drops):
        if drop.id == file_id:
            return position
    return seed


def _clean_picks(plan: MemePlanLLM, *, duration: float, seed: int, max_cues: int) -> tuple[SfxCue, ...]:
    cues: list[SfxCue] = []
    placed: list[float] = []
    for pick in plan.picks:
        if len(cues) >= max_cues:
            break
        t = float(pick.at)
        if t < QUIET_HEAD or t > duration - QUIET_TAIL:
            continue
        if any(abs(t - other) < MIN_GAP for other in placed):
            continue
        cues.append(SfxCue(
            id=f"m.{t:.2f}.sfx", start=t, end=t, sound=pick.sound,
            seed=_seed_for_file(pick.sound, pick.file, 0, seed),
            gain_db=SFX_TRIM_DB.get(pick.sound, 0.0), origin="auto",
        ))
        placed.append(t)
    return tuple(sorted(cues, key=lambda c: c.start))


async def plan_meme_llm(
    lines: Sequence[dict],
    *,
    duration: float,
    seed: int,
    max_cues: int,
    fallback_beats: EditBeats,
) -> MemeSelection:
    """Ask the configured LLM for semantic picks; fall back to the beat planner if it cannot answer."""
    runtime_config = get_config()
    apply_settings_to_process_env(runtime_config.as_runtime_settings())
    agent = Agent(
        _ai._build_model_chain(runtime_config),
        output_type=MemePlanLLM,
        system_prompt="You choose sound effects from a transcript. Return only the requested structured output.",
        retries=2,
    )
    try:
        result = await _ai._run_transcript_analysis(agent, _build_prompt(lines, duration, max_cues))
        picked: MemePlanLLM = result.output
        cues = _clean_picks(picked, duration=duration, seed=seed, max_cues=max_cues)
        music = None
        if picked.music_bed or picked.music_mood:
            music = MusicBed(
                mood=picked.music_mood, bed=picked.music_bed or f"{picked.music_mood}-",
                gain_db=meme_music_gain_db(), duck_db=meme_music_duck_db(),
            )
        logger.info("meme_llm picked cues=%d music=%s", len(cues), music.bed if music else "none")
        return MemeSelection(cues=cues, music=music)
    except Exception as exc:  # noqa: BLE001 - a failed model call must not cost the clip
        logger.warning("meme_llm_failed (%s); using beat-based sounds", type(exc).__name__)
        return MemeSelection(cues=plan_meme_sfx(fallback_beats, duration=duration, seed=seed, max_cues=max_cues))
