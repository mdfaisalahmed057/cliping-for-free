"""Minimal broll stub (b-roll overlays disabled in standalone pipeline)."""
from __future__ import annotations

BRollSession = None

def broll_configured(*args, **kwargs) -> bool:
    return False

async def broll_overlays_for(*args, **kwargs) -> list:
    return []

async def plan_clip_broll(*args, **kwargs):
    return None

