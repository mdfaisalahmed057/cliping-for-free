"""Social provider registry."""
from __future__ import annotations

from typing import Dict, List, Optional, Type

from ..config import Settings, get_settings
from .base import SUPPORTED_PLATFORMS, SocialProvider
from .instagram import InstagramProvider
from .x_provider import XProvider
from .youtube import YouTubeProvider

_PROVIDERS: Dict[str, Type[SocialProvider]] = {
    "youtube": YouTubeProvider,
    "instagram": InstagramProvider,
    "x": XProvider,
}

SETUP_HINTS = {
    "youtube": "Set YOUTUBE_OAUTH_CLIENT_ID and YOUTUBE_OAUTH_CLIENT_SECRET in .env",
    "instagram": "Set INSTAGRAM_APP_ID, INSTAGRAM_APP_SECRET, and PUBLIC_MEDIA_BASE_URL in .env",
    "x": "Set X_CLIENT_ID and X_CLIENT_SECRET in .env (X API tier with media.write + tweet.write)",
}


def get_provider(platform: str, settings: Optional[Settings] = None) -> SocialProvider:
    key = (platform or "").strip().lower()
    cls = _PROVIDERS.get(key)
    if cls is None:
        raise ValueError(f"Unsupported social platform: {platform}")
    return cls(settings or get_settings())


def list_provider_statuses(settings: Optional[Settings] = None) -> List[dict]:
    cfg = settings or get_settings()
    items = []
    for key in SUPPORTED_PLATFORMS:
        provider = get_provider(key, cfg)
        items.append(
            {
                "platform": key,
                "display_name": provider.display_name,
                "configured": provider.is_configured,
                "supported_privacy_levels": list(provider.supported_privacy_levels),
                "default_privacy_level": provider.default_privacy_level,
                "setup_hint": None if provider.is_configured else SETUP_HINTS[key],
            }
        )
    return items

