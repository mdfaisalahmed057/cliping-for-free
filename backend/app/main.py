"""FastAPI application entry point for the standalone Clipping backend."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import auth, clips, dashboard, editor, jobs, publish, settings, social, uploads
from .config import get_settings
from .database import init_db
from .social.manager import publish_worker_loop

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("clipping.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    stop_event = asyncio.Event()
    worker_task = asyncio.create_task(publish_worker_loop(stop_event))
    logger.info("Clipping backend initialized")
    try:
        yield
    finally:
        stop_event.set()
        await worker_task


cfg = get_settings()
app = FastAPI(
    title="Clipping Studio API",
    description="Standalone AI video clipping and multi-platform social publishing API.",
    version="1.0.0",
    lifespan=lifespan,
)

origins = {
    cfg.frontend_url.rstrip("/"),
    "http://localhost:3000",
    "http://127.0.0.1:3000",
}
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(uploads.router)
app.include_router(jobs.router)
app.include_router(clips.router)
app.include_router(social.router)
app.include_router(publish.router)
app.include_router(editor.router)
app.include_router(settings.router)


@app.get("/health")
async def health():
    return {"ok": True, "service": "clipping-backend"}

