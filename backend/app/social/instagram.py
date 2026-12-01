"""Instagram Reels publishing via the official Meta Instagram Login API."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

from ..config import Settings, get_settings
from .base import (
    DEFAULT_HTTP_TIMEOUT,
    AccountProfile,
    OAuthTokens,
    PublishRequest,
    PublishResult,
    SocialProvider,
    SocialProviderError,
    ambiguous_outcome,
    build_caption,
)

logger = logging.getLogger(__name__)

API_VERSION = "v26.0"
AUTHORIZE_URL = "https://www.instagram.com/oauth/authorize"
SHORT_TOKEN_URL = "https://api.instagram.com/oauth/access_token"
GRAPH_BASE = "https://graph.instagram.com"
GRAPH_API = f"{GRAPH_BASE}/{API_VERSION}"

SCOPES = (
    "instagram_business_basic",
    "instagram_business_content_publish",
    "instagram_business_manage_insights",
)
CAPTION_MAX_LENGTH = 2200
CONTAINER_POLL_INTERVAL = 5
CONTAINER_POLL_TIMEOUT = 600


class InstagramProvider(SocialProvider):
    name = "instagram"
    display_name = "Instagram"
    supported_privacy_levels = ("public",)
    default_privacy_level = "public"
    needs_local_file = False

    def __init__(self, settings: Optional[Settings] = None, session=None):
        super().__init__(session)
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.instagram_app_id and self.settings.instagram_app_secret)

    def build_authorize_url(
        self, *, state: str, redirect_uri: str, code_challenge: Optional[str] = None
    ) -> str:
        params = {
            "client_id": self.settings.instagram_app_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": ",".join(SCOPES),
            "state": state,
        }
        return f"{AUTHORIZE_URL}?{urlencode(params)}"

    def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: Optional[str] = None
    ) -> OAuthTokens:
        code = code.split("#")[0]
        short_res = self.http.post(
            SHORT_TOKEN_URL,
            data={
                "client_id": self.settings.instagram_app_id,
                "client_secret": self.settings.instagram_app_secret,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code": code,
            },
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if short_res.status_code >= 400:
            raise SocialProviderError(
                f"Instagram token exchange failed: {self._extract_error(short_res)}"
            )
        short_token = short_res.json().get("access_token")
        if not short_token:
            raise SocialProviderError("Instagram did not return an access token")

        long_res = self.http.get(
            f"{GRAPH_BASE}/access_token",
            params={
                "grant_type": "ig_exchange_token",
                "client_secret": self.settings.instagram_app_secret,
                "access_token": short_token,
            },
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if long_res.status_code >= 400:
            raise SocialProviderError(
                f"Instagram long-lived token exchange failed: {self._extract_error(long_res)}"
            )
        tokens = self._parse_long_lived(long_res.json())
        tokens.scopes = ",".join(SCOPES)
        return tokens

    def refresh_tokens(self, refresh_token: str) -> OAuthTokens:
        res = self.http.get(
            f"{GRAPH_BASE}/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": refresh_token},
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if res.status_code >= 400:
            raise SocialProviderError(
                f"Instagram token refresh failed: {self._extract_error(res)}",
                reauth=True,
            )
        return self._parse_long_lived(res.json())

    @staticmethod
    def _parse_long_lived(payload: Dict[str, Any]) -> OAuthTokens:
        token = payload.get("access_token")
        if not token:
            raise SocialProviderError("Instagram did not return a long-lived token")
        expires_in = payload.get("expires_in")
        expires_at = (
            datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
            if expires_in
            else None
        )
        return OAuthTokens(access_token=token, refresh_token=token, expires_at=expires_at, raw=payload)

    def list_accounts(self, access_token: str) -> List[AccountProfile]:
        res = self.http.get(
            f"{GRAPH_API}/me",
            params={"fields": "id,user_id,username,name,profile_picture_url,account_type"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        self._raise_for_status(res, "load the Instagram profile")
        payload = res.json()
        ig_id = str(payload.get("user_id") or payload.get("id") or "")
        if not ig_id:
            raise SocialProviderError("Instagram did not return an account ID")
        account_type = payload.get("account_type")
        if account_type and account_type.upper() not in {"BUSINESS", "MEDIA_CREATOR", "CREATOR"}:
            raise SocialProviderError(
                f"Instagram publishing requires a Business or Creator account (got '{account_type}')."
            )
        return [
            AccountProfile(
                external_account_id=ig_id,
                display_name=payload.get("name") or payload.get("username") or ig_id,
                username=payload.get("username"),
                avatar_url=payload.get("profile_picture_url"),
                metadata={"ig_user_id": ig_id, "account_type": account_type},
            )
        ]

    def publish(
        self,
        access_token: str,
        request: PublishRequest,
        token_secret: Optional[str] = None,
    ) -> PublishResult:
        if not request.public_media_url:
            raise SocialProviderError(
                "Instagram Reels API requires a publicly reachable video URL. Set PUBLIC_MEDIA_BASE_URL in .env."
            )
        caption = build_caption(request.caption or request.title, request.hashtags, CAPTION_MAX_LENGTH)
        create_res = self.http.post(
            f"{GRAPH_API}/me/media",
            data={
                "media_type": "REELS",
                "video_url": request.public_media_url,
                "caption": caption,
                "share_to_feed": "true",
            },
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        self._raise_for_status(create_res, "create Instagram media container")
        container_id = create_res.json().get("id")
        if not container_id:
            raise SocialProviderError("Instagram did not return a media container ID")

        if request.on_progress:
            request.on_progress(40)
        self._wait_for_container(access_token, container_id)
        if request.on_progress:
            request.on_progress(80)

        with ambiguous_outcome("publish the Instagram Reel"):
            pub_res = self.http.post(
                f"{GRAPH_API}/me/media_publish",
                data={"creation_id": container_id},
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=DEFAULT_HTTP_TIMEOUT,
            )
            self._raise_for_status(pub_res, "publish the Instagram Reel")
            media_id = pub_res.json().get("id")
        if not media_id:
            raise SocialProviderError("Instagram publish finished without a media ID")

        permalink = None
        link_res = self.http.get(
            f"{GRAPH_API}/{media_id}",
            params={"fields": "permalink"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if link_res.status_code < 400:
            permalink = link_res.json().get("permalink")

        if request.on_progress:
            request.on_progress(100)
        return PublishResult(
            external_post_id=str(media_id),
            external_url=permalink,
            raw={"container_id": container_id},
        )

    def _wait_for_container(self, access_token: str, container_id: str) -> None:
        deadline = time.monotonic() + CONTAINER_POLL_TIMEOUT
        while True:
            res = self.http.get(
                f"{GRAPH_API}/{container_id}",
                params={"fields": "status_code,status"},
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=DEFAULT_HTTP_TIMEOUT,
            )
            self._raise_for_status(res, "check Instagram container status")
            payload = res.json()
            status_code = payload.get("status_code")
            if status_code == "FINISHED":
                return
            if status_code in {"ERROR", "EXPIRED"}:
                raise SocialProviderError(
                    f"Instagram failed to process video: {payload.get('status') or status_code}"
                )
            if time.monotonic() > deadline:
                raise SocialProviderError("Timed out waiting for Instagram container", retryable=True)
            time.sleep(CONTAINER_POLL_INTERVAL)

    def _raise_for_status(self, response, action: str) -> None:
        if response.status_code < 400:
            return
        message = self._extract_error(response)
        lowered = message.lower()
        if response.status_code == 401 or "oauth" in lowered or "(190)" in message:
            raise SocialProviderError(
                f"Instagram credentials rejected while trying to {action}: {message}",
                reauth=True,
            )
        retryable = response.status_code >= 500 or "(4)" in message or "(17)" in message
        raise SocialProviderError(f"Failed to {action}: {message}", retryable=retryable)

