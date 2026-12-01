"""Sparse, transcript-matched sound effects for a clip (``MEME_SFX``).

The beat model (or the heuristic) already tags the moments of a clip from its transcript. This turns the few
strongest of those beats into a handful of ``SfxCue``s on the built-in sound families, whose files a self-hoster
can replace with their own pack through ``FX_LIBRARY_DIR`` (``record_scratch`` = the "bruh / nope / awkward"
moment, ``boom`` = a shock or reveal, ``cash_register`` = money, ``riser`` = a build, ``whoosh`` = the hook).

Pure and deterministic like the resolver: no I/O, no model call, the same beats always give the same cues. It
never raises and never returns more than ``max_cues`` cues, spaced apart and clear of the clip's edges and of any
sound effect the plan already carries, so it only ever adds the one or two sounds a moment actually needs.
"""
from __future__ import annotations

from typing import Sequence

from .contracts import EditBeats, FxCue, SfxCue
from .resolver import CURRENCY_PREFIXES, QUIET_HEAD, QUIET_TAIL, SERIOUS_DROP_SOUNDS, SFX_TRIM_DB
from .rng import cue_seed

MEME_SFX_GAP = 2.5            # s between two added sounds
EXISTING_SFX_GAP = 1.0        # s clear of a sound effect the plan already has
MAX_CUE_ID = 32

# beat kind -> (sound family, priority). Higher priority wins the budget first.
_KIND_SOUND: dict[str, tuple[str, int]] = {
    "payoff": ("impact", 7),
    "hook": ("whoosh", 6),
    "punchline": ("record_scratch", 5),
    "build": ("riser", 3),
    "emotional_turn": ("impact", 2),
}


def _sound_for(beat) -> tuple[str, int] | None:
    """The sound family a beat calls for, or None when it does not need one."""
    kind = beat.kind
    if kind == "number":
        return ("cash_register", 4) if beat.prefix in CURRENCY_PREFIXES else None
    if kind == "emphasis":
        return ("impact", 1) if beat.strength >= 3 else None
    if kind == "swear":
        return None
    base = _KIND_SOUND.get(kind)
    if base is None:
        return None
    sound, priority = base
    if kind == "payoff" and beat.tone == "shocked":
        sound = "boom"
    elif kind == "emotional_turn":
        if beat.tone == "awkward":
            sound = "record_scratch"
        elif beat.tone == "shocked":
            sound = "boom"
    return sound, priority


def plan_meme_sfx(
    beats: EditBeats,
    *,
    duration: float,
    seed: int,
    existing_cues: Sequence[FxCue] = (),
    max_cues: int = 3,
) -> tuple[SfxCue, ...]:
    """Up to ``max_cues`` sound effects on the strongest beats, on the S/E clock. Empty when nothing fits."""
    if max_cues <= 0 or not beats.beats or beats.timing == "none" or duration <= 0:
        return ()
    serious = beats.sensitivity == "serious"
    existing_sfx = [c.start for c in existing_cues if isinstance(c, SfxCue)]
    covered_beats = {c.beat for c in existing_cues if isinstance(c, SfxCue) and c.beat}

    candidates: list[tuple[int, int, float, object, str]] = []
    for beat in beats.beats:
        if beat.id in covered_beats:
            continue
        picked = _sound_for(beat)
        if picked is None:
            continue
        sound, priority = picked
        if serious and sound in SERIOUS_DROP_SOUNDS:
            continue
        t = float(beat.start)
        if t < QUIET_HEAD or t > duration - QUIET_TAIL:
            continue
        candidates.append((-priority, -beat.strength, t, beat, sound))

    cues: list[SfxCue] = []
    placed: list[float] = []
    for _neg_priority, _neg_strength, t, beat, sound in sorted(candidates, key=lambda c: (c[0], c[1], c[2])):
        if len(cues) >= max_cues:
            break
        if any(abs(t - other) < MEME_SFX_GAP for other in placed):
            continue
        if any(abs(t - other) < EXISTING_SFX_GAP for other in existing_sfx):
            continue
        cue_id = f"m.{beat.id}.sfx"[:MAX_CUE_ID]
        cues.append(SfxCue(
            id=cue_id,
            start=t,
            end=t,
            seed=cue_seed(seed, beat.id, "meme"),
            beat=beat.id,
            origin="auto",
            sound=sound,
            variant=0,
            gain_db=SFX_TRIM_DB.get(sound, 0.0),
        ))
        placed.append(t)
    return tuple(sorted(cues, key=lambda c: (c.start, c.id)))