"""X / Twitter video publishing via official X API v2 (OAuth 2.0 PKCE + Chunked Media Upload)."""
from __future__ import annotations

import logging
import os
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

AUTHORIZE_URL = "https://twitter.com/i/oauth2/authorize"
TOKEN_URL = "https://api.x.com/2/oauth2/token"
REVOKE_URL = "https://api.x.com/2/oauth2/revoke"
USERS_ME_URL = "https://api.x.com/2/users/me"
TWEETS_URL = "https://api.x.com/2/tweets"
MEDIA_UPLOAD_V2_URL = "https://api.x.com/2/media/upload"

SCOPES = ("tweet.read", "tweet.write", "users.read", "media.write", "offline.access")
POST_MAX_LENGTH = 280
CHUNK_SIZE = 2 * 1024 * 1024  # 2 MB
MEDIA_POLL_TIMEOUT = 300


class XProvider(SocialProvider):
    name = "x"
    display_name = "X (Twitter)"
    supported_privacy_levels = ("public",)
    default_privacy_level = "public"

    def __init__(self, settings: Optional[Settings] = None, session=None):
        super().__init__(session)
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.x_client_id and self.settings.x_client_secret)

    @property
    def uses_pkce(self) -> bool:
        return True

    def build_authorize_url(
        self, *, state: str, redirect_uri: str, code_challenge: Optional[str] = None
    ) -> str:
        params = {
            "response_type": "code",
            "client_id": self.settings.x_client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(SCOPES),
            "state": state,
            "code_challenge": code_challenge or "",
            "code_challenge_method": "S256",
        }
        return f"{AUTHORIZE_URL}?{urlencode(params)}"

    def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: Optional[str] = None
    ) -> OAuthTokens:
        res = self.http.post(
            TOKEN_URL,
            auth=(self.settings.x_client_id or "", self.settings.x_client_secret or ""),
            data={
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier or "",
            },
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if res.status_code >= 400:
            raise SocialProviderError(f"X token exchange failed: {self._extract_error(res)}")
        return self._parse_tokens(res.json())

    def refresh_tokens(self, refresh_token: str) -> OAuthTokens:
        res = self.http.post(
            TOKEN_URL,
            auth=(self.settings.x_client_id or "", self.settings.x_client_secret or ""),
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        if res.status_code >= 400:
            raise SocialProviderError(
                f"X token refresh failed: {self._extract_error(res)}",
                reauth=True,
            )
        tokens = self._parse_tokens(res.json())
        tokens.refresh_token = tokens.refresh_token or refresh_token
        return tokens

    @staticmethod
    def _parse_tokens(payload: Dict[str, Any]) -> OAuthTokens:
        access_token = payload.get("access_token")
        if not access_token:
            raise SocialProviderError("X did not return an access token")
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
        res = self.http.get(
            USERS_ME_URL,
            params={"user.fields": "id,name,username,profile_image_url"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        self._raise_for_status(res, "load X account profile")
        data = res.json().get("data") or {}
        user_id = str(data.get("id") or "")
        if not user_id:
            raise SocialProviderError("X did not return a user ID")
        username = data.get("username")
        return [
            AccountProfile(
                external_account_id=user_id,
                display_name=data.get("name") or username or user_id,
                username=f"@{username}" if username else None,
                avatar_url=data.get("profile_image_url"),
                metadata={"username": username},
            )
        ]

    def publish(
        self,
        access_token: str,
        request: PublishRequest,
        token_secret: Optional[str] = None,
    ) -> PublishResult:
        file_size = os.path.getsize(request.file_path)
        headers = {"Authorization": f"Bearer {access_token}"}

        # 1. Initialize chunked video upload (X API v2 media/upload)
        init_res = self.http.post(
            f"{MEDIA_UPLOAD_V2_URL}/initialize",
            json={
                "media_category": "tweet_video",
                "media_type": "video/mp4",
                "total_bytes": file_size,
            },
            headers=headers,
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        self._raise_for_status(init_res, "initialize X video upload")
        media_id = (init_res.json().get("data") or {}).get("id") or init_res.json().get("media_id_string")
        if not media_id:
            raise SocialProviderError("X did not return a media ID")

        # 2. Append chunks
        with open(request.file_path, "rb") as handle:
            segment_index = 0
            uploaded = 0
            while True:
                chunk = handle.read(CHUNK_SIZE)
                if not chunk:
                    break
                append_res = self.http.post(
                    f"{MEDIA_UPLOAD_V2_URL}/{media_id}/append",
                    data={"segment_index": str(segment_index)},
                    files={"media": ("chunk.mp4", chunk, "application/octet-stream")},
                    headers=headers,
                    timeout=max(DEFAULT_HTTP_TIMEOUT, 180),
                )
                self._raise_for_status(append_res, f"upload X video chunk {segment_index}")
                segment_index += 1
                uploaded += len(chunk)
                if request.on_progress and file_size > 0:
                    request.on_progress(min(80, int((uploaded / file_size) * 80)))

        # 3. Finalize & poll processing status
        fin_res = self.http.post(
            f"{MEDIA_UPLOAD_V2_URL}/{media_id}/finalize",
            headers=headers,
            timeout=DEFAULT_HTTP_TIMEOUT,
        )
        self._raise_for_status(fin_res, "finalize X video upload")
        proc_info = (fin_res.json().get("data") or {}).get("processing_info") or fin_res.json().get("processing_info")
        if proc_info:
            self._wait_for_processing(headers, str(media_id), proc_info)
        if request.on_progress:
            request.on_progress(90)

        # 4. Create tweet with attached media
        text = build_caption(request.caption or request.title, request.hashtags, POST_MAX_LENGTH)
        with ambiguous_outcome("publish X post"):
            tweet_res = self.http.post(
                TWEETS_URL,
                json={"text": text, "media": {"media_ids": [str(media_id)]}},
                headers=headers,
                timeout=DEFAULT_HTTP_TIMEOUT,
            )
            self._raise_for_status(tweet_res, "publish X post")
            tweet_data = tweet_res.json().get("data") or {}
        tweet_id = tweet_data.get("id")
        if not tweet_id:
            raise SocialProviderError("X post finished without a tweet ID")

        username = (request.account_metadata or {}).get("username")
        url = (
            f"https://x.com/{username}/status/{tweet_id}"
            if username
            else f"https://x.com/i/web/status/{tweet_id}"
        )
        if request.on_progress:
            request.on_progress(100)
        return PublishResult(external_post_id=str(tweet_id), external_url=url, raw=tweet_data)

    def _wait_for_processing(self, headers: Dict[str, str], media_id: str, proc_info: Dict[str, Any]) -> None:
        deadline = time.monotonic() + MEDIA_POLL_TIMEOUT
        info = proc_info
        while info:
            state = info.get("state")
            if state == "succeeded":
                return
            if state == "failed":
                err = (info.get("error") or {}).get("message") or "Media processing failed"
                raise SocialProviderError(f"X rejected the video: {err}")
            if time.monotonic() > deadline:
                raise SocialProviderError("Timed out waiting for X video processing", retryable=True)
            wait = min(int(info.get("check_after_secs") or 5), 15)
            time.sleep(wait)
            res = self.http.get(
                MEDIA_UPLOAD_V2_URL,
                params={"command": "STATUS", "media_id": media_id},
                headers=headers,
                timeout=DEFAULT_HTTP_TIMEOUT,
            )
            self._raise_for_status(res, "check X media status")
            info = (res.json().get("data") or {}).get("processing_info") or res.json().get("processing_info")

    def _raise_for_status(self, response, action: str) -> None:
        if response.status_code < 400:
            return
        message = self._extract_error(response)
        if response.status_code == 401:
            raise SocialProviderError(
                f"X rejected credentials while trying to {action}: {message}",
                reauth=True,
            )
        retryable = response.status_code in (429, 500, 502, 503, 504)
        raise SocialProviderError(f"Failed to {action}: {message}", retryable=retryable)

