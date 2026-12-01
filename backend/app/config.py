"""Environment-based configuration for the Clipping backend."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_ROOT = BACKEND_DIR.parent
load_dotenv(APP_ROOT / ".env")
load_dotenv(BACKEND_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    backend_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:3000"

    database_url: str = f"sqlite+aiosqlite:///{(APP_ROOT / 'storage' / 'clipping.db').as_posix()}"
    storage_dir: Path = APP_ROOT / "storage"
    public_media_base_url: Optional[str] = None

    jwt_secret: str = ""
    encryption_key: str = ""
    local_auto_login: bool = True
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    # Transcription & AI
    transcription_provider: str = "assemblyai"
    assembly_ai_api_key: Optional[str] = None
    whisper_model_size: str = "base"

    llm: Optional[str] = None
    llm_fallbacks: str = ""
    openai_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    ollama_base_url: Optional[str] = None

    # Video & Live Stream limits
    max_upload_bytes: int = 15_000_000_000  # 15 GB
    max_video_duration_seconds: int = 21_600  # 6 hours
    live_stream_max_capture_seconds: int = 1_800  # 30 minutes default capture
    max_clips_default: int = 5
    youtube_proxy_url: Optional[str] = None

    # Social OAuth
    youtube_oauth_client_id: Optional[str] = None
    youtube_oauth_client_secret: Optional[str] = None

    instagram_app_id: Optional[str] = None
    instagram_app_secret: Optional[str] = None

    x_client_id: Optional[str] = None
    x_client_secret: Optional[str] = None
    x_api_key: Optional[str] = None
    x_api_secret: Optional[str] = None

    @property
    def resolved_storage_dir(self) -> Path:
        path = Path(self.storage_dir)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    def user_storage_dir(self, user_id: str) -> Path:
        root = self.resolved_storage_dir / "users" / user_id
        for sub in ("uploads", "chunks", "clips", "thumbnails", "cache"):
            (root / sub).mkdir(parents=True, exist_ok=True)
        return root


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

