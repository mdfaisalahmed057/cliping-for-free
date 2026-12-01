"""Application settings inspection (never exposes secrets)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...config import get_settings
from ...models import User
from ...security import get_current_user
from ...social.registry import list_provider_statuses

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_app_settings(current_user: User = Depends(get_current_user)):
    s = get_settings()
    return {
        "transcription": {
            "provider": s.transcription_provider,
            "assemblyai_configured": bool(s.assembly_ai_api_key),
            "whisper_model": s.whisper_model_size,
        },
        "llm": {
            "primary": s.llm or "not configured",
            "fallbacks": s.llm_fallbacks,
            "openai_configured": bool(s.openai_api_key),
            "openrouter_configured": bool(s.openrouter_api_key),
            "anthropic_configured": bool(s.anthropic_api_key),
            "google_configured": bool(s.google_api_key),
            "groq_configured": bool(s.groq_api_key),
        },
        "limits": {
            "max_upload_gb": round(s.max_upload_bytes / (1024**3), 1),
            "max_video_duration_hours": round(s.max_video_duration_seconds / 3600, 1),
            "live_stream_max_capture_minutes": round(s.live_stream_max_capture_seconds / 60, 1),
        },
        "storage": {
            "public_media_base_url": s.public_media_base_url,
            "database_backend": "sqlite" if s.database_url.startswith("sqlite") else "postgresql",
        },
        "social_providers": list_provider_statuses(s),
    }

