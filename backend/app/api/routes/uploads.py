"""Chunked & direct upload routes for big videos (up to 15+ GB)."""
from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from ...config import get_settings
from ...models import User
from ...schemas import ChunkCompleteRequest, ChunkInitRequest
from ...security import get_current_user
from ...video.live_and_large import ALLOWED_VIDEO_SUFFIXES, ChunkedUploadManager

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


@router.post("/init")
async def init_chunked_upload(
    payload: ChunkInitRequest,
    current_user: User = Depends(get_current_user),
):
    user_dir = get_settings().user_storage_dir(current_user.id)
    mgr = ChunkedUploadManager(user_dir)
    try:
        return mgr.init_upload(payload.filename, payload.total_size, payload.total_chunks)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/chunk")
async def upload_chunk(
    upload_id: str = Form(...),
    chunk_index: int = Form(...),
    chunk: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    user_dir = get_settings().user_storage_dir(current_user.id)
    mgr = ChunkedUploadManager(user_dir)
    try:
        written = await asyncio.to_thread(mgr.write_chunk, upload_id, chunk_index, chunk.file)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"upload_id": upload_id, "chunk_index": chunk_index, "bytes_written": written}


@router.post("/complete")
async def complete_chunked_upload(
    payload: ChunkCompleteRequest,
    current_user: User = Depends(get_current_user),
):
    user_dir = get_settings().user_storage_dir(current_user.id)
    mgr = ChunkedUploadManager(user_dir)
    try:
        dest, meta = await asyncio.to_thread(mgr.complete_upload, payload.upload_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "file_path": str(dest),
        "filename": meta["filename"],
        "file_size_bytes": dest.stat().st_size,
    }


@router.post("/direct")
async def direct_upload(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_VIDEO_SUFFIXES:
        raise HTTPException(status_code=400, detail=f"Unsupported video format: {suffix or 'unknown'}")
    user_dir = get_settings().user_storage_dir(current_user.id)
    dest = user_dir / "uploads" / f"{uuid.uuid4().hex[:12]}{suffix}"
    with dest.open("wb") as out:
        await asyncio.to_thread(shutil.copyfileobj, file.file, out, 8 * 1024 * 1024)
    return {
        "file_path": str(dest),
        "filename": file.filename or dest.name,
        "file_size_bytes": dest.stat().st_size,
    }

