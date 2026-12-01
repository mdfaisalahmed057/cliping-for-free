"""YouTube Shorts & Video publishing via Google OAuth 2.0 + YouTube Data API v3."""
from __future__ import annotations

import logging
import os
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

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API_BASE = "https://www.googleapis.com/youtube/v3"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMBNAIL_UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"

SCOPES = (
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
)
TITLE_MAX_LENGTH = 100
DESCRIPTION_MAX_LENGTH = 5000
CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB chunks for resumable upload progress


class YouTubeProvider(SocialProvider):
    name = "youtube"
    display_name = "YouTube"

    def __init__(self, settings: Optional[Settings] = None, session=None):
        super().__init__(session)
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return bool(
            self.settings.youtube_oauth_client_id
            and self.settings.youtube_oauth_client_secret
        )

    def build_authorize_url(
        self, *, state: str, redirect_uri: str, code_challenge: Optional[str] = None
    ) -> str:
        params = {
            "client_id": self.settings.youtube_oauth_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent select_account",
            "include_granted_scopes": "true",
            "state": state,
        }
        return f"{AUTHORIZE_URL}?{urlencode(params)}"

    def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: Optional[str] = None
    ) -> OAuthTokens:
        response = self.http.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": self.settings.youtube_oauth_client_id,
                "client_secret": self.settings.youtube_oauth_client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if response.status_code >= 400:
            raise SocialProviderError(
                f"YouTube token exchange failed: {self._extract_error(response)}"
            )
        return self._parse_tokens(response.json())

    def refresh_tokens(self, refresh_token: str) -> OAuthTokens:
        response = self.http.post(
            TOKEN_URL,
            data={
                "refresh_token": refresh_token,
                "client_id": self.settings.youtube_oauth_client_id,
                "client_secret": self.settings.youtube_oauth_client_secret,
                "grant_type": "refresh_token",
            },
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if response.status_code >= 400:
            raise SocialProviderError(
                f"YouTube token refresh failed: {self._extract_error(response)}",
                reauth=True,
            )
        tokens = self._parse_tokens(response.json())
        tokens.refresh_token = tokens.refresh_token or refresh_token
        return tokens

    @staticmethod
    def _parse_tokens(payload: Dict[str, Any]) -> OAuthTokens:
        access_token = payload.get("access_token")
        if not access_token:
            raise SocialProviderError("YouTube did not return an access token")
        expires_in = payload.get("expires_in")
        expires_at = (
            datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
            if expires_in
            else None
        )
        return OAuthTokens(
            access_token=access_token,
            refresh_token=payload.get("refresh_token"),
            expires_at=expires_at,
            scopes=payload.get("scope"),
            raw=payload,
        )

    def list_accounts(self, access_token: str) -> List[AccountProfile]:
        """Return all YouTube channels accessible by this OAuth token."""
        channels: List[AccountProfile] = []
        page_token: Optional[str] = None
        while True:
            params: Dict[str, Any] = {
                "part": "snippet,statistics",
                "mine": "true",
                "maxResults": 50,
            }
            if page_token:
                params["pageToken"] = page_token
            response = self.http.get(
                f"{API_BASE}/channels",
                params=params,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=DEFAULT_HTTP_TIMEOUT,
            )
            self._raise_for_status(response, "load YouTube channels")
            payload = response.json()
            for ch in payload.get("items") or []:
                snippet = ch.get("snippet", {})
                thumbs = snippet.get("thumbnails", {})
                avatar = (thumbs.get("default") or thumbs.get("medium") or {}).get("url")
                custom_url = snippet.get("customUrl")
                channels.append(
                    AccountProfile(
                        external_account_id=ch["id"],
                        display_name=snippet.get("title") or custom_url or ch["id"],
                        username=custom_url,
                        avatar_url=avatar,
                        metadata={
                            "channel_id": ch["id"],
                            "custom_url": custom_url,
                            "subscriber_count": (ch.get("statistics") or {}).get("subscriberCount"),
                        },
                    )
                )
            page_token = payload.get("nextPageToken")
            if not page_token:
                break
        if not channels:
            raise SocialProviderError(
                "This Google account has no YouTube channel. Select or create a channel first."
            )
        return channels

    def revoke_tokens(
        self, access_token: Optional[str], refresh_token: Optional[str]
    ) -> bool:
        token = refresh_token or access_token
        if not token:
            return False
        response = self.http.post(
            REVOKE_URL,
            data={"token": token},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        return response.status_code < 400

    def publish(
        self,
        access_token: str,
        request: PublishRequest,
        token_secret: Optional[str] = None,
    ) -> PublishResult:
        privacy = request.privacy_level if request.privacy_level in ("public", "unlisted", "private") else "private"
        title = (request.title or "").strip()[:TITLE_MAX_LENGTH] or "Untitled clip"
        hashtags = list(request.hashtags)
        if not any(t.lower().lstrip("#") == "shorts" for t in hashtags):
            hashtags.append("Shorts")
        description = build_caption(request.caption, hashtags, DESCRIPTION_MAX_LENGTH)
        tags = [t.lstrip("#") for t in hashtags if t.strip("# ")][:30]

        file_size = os.path.getsize(request.file_path)
        metadata = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags,
                "categoryId": "22",
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }

        init_res = self.http.post(
            UPLOAD_URL,
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4",
                "X-Upload-Content-Length": str(file_size),
            },
            json=metadata,
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        self._raise_for_status(init_res, "start the YouTube upload")
        upload_url = init_res.headers.get("Location")
        if not upload_url:
            raise SocialProviderError("YouTube did not return an upload session URL")

        payload: Dict[str, Any] = {}
        with ambiguous_outcome("upload the video to YouTube"):
            with open(request.file_path, "rb") as handle:
                offset = 0
                while offset < file_size:
                    chunk = handle.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    end = offset + len(chunk) - 1
                    chunk_res = self.http.put(
                        upload_url,
                        data=chunk,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(chunk)),
                            "Content-Range": f"bytes {offset}-{end}/{file_size}",
                        },
                        timeout=max(DEFAULT_HTTP_TIMEOUT, 300),
                    )
                    offset += len(chunk)
                    if request.on_progress and file_size > 0:
                        request.on_progress(min(95, int((offset / file_size) * 95)))
                    if chunk_res.status_code in (200, 201):
                        payload = chunk_res.json()
                        break
                    if chunk_res.status_code != 308:
                        self._raise_for_status(chunk_res, "upload the video to YouTube")

        video_id = payload.get("id")
        if not video_id:
            raise SocialProviderError("YouTube upload finished without a video ID")

        if request.thumbnail_path and os.path.isfile(request.thumbnail_path):
            self._set_thumbnail(access_token, video_id, request.thumbnail_path)

        if request.on_progress:
            request.on_progress(100)

        return PublishResult(
            external_post_id=video_id,
            external_url=f"https://www.youtube.com/watch?v={video_id}",
            raw=payload,
        )

    def _set_thumbnail(self, access_token: str, video_id: str, thumb_path: str) -> None:
        ext = os.path.splitext(thumb_path)[1].lower()
        media_type = "image/png" if ext == ".png" else "image/jpeg"
        with open(thumb_path, "rb") as f:
            content = f.read()
        if len(content) > 2_000_000:
            logger.warning("Skipping YouTube thumbnail (>2MB): %s", thumb_path)
            return
        res = self.http.post(
            THUMBNAIL_UPLOAD_URL,
            params={"videoId": video_id, "uploadType": "media"},
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": media_type},
            data=content,
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if res.status_code >= 400:
            logger.warning("YouTube thumbnail upload failed (video %s): %s", video_id, res.text[:200])

    def _raise_for_status(self, response, action: str) -> None:
        if response.status_code < 400:
            return
        message = self._extract_error(response)
        if response.status_code == 401:
            raise SocialProviderError(
                f"YouTube rejected credentials while trying to {action}: {message}",
                reauth=True,
            )
        retryable = response.status_code in (403, 429, 500, 502, 503, 504) and (
            "quota" in message.lower() or "rate" in message.lower() or response.status_code >= 500
        )
        raise SocialProviderError(f"Failed to {action}: {message}", retryable=retryable)

