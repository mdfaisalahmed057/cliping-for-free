"""Minimal upload_ingest stub for standalone video_service."""
from __future__ import annotations

def read_upload_reference(url: str):
    return None

def upload_needs_remote_copy(*args, **kwargs) -> bool:
    return False

async def materialize_stored_upload(*args, **kwargs):
    return None

async def persist_local_upload(*args, **kwargs):
    return None
