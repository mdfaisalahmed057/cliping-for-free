"""Shared types and provider interface for multi-platform social publishing."""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, Iterator, List, Optional

import requests

SUPPORTED_PLATFORMS = ("youtube", "instagram", "x")
PRIVACY_LEVELS = ("public", "unlisted", "private")
DEFAULT_HTTP_TIMEOUT = 60
OUTCOME_UNKNOWN_MESSAGE = "Upload outcome unknown; check your account before retrying."

_SECRET_PARAM_RE = re.compile(
    r"(?i)\b(access_token|refresh_token|id_token|client_secret|code_verifier|code"
    r"|upload_token|upload_id|token|oauth_token|oauth_token_secret)"
    r"=[^&\s\"'<>]+"
)
_SECRET_FIELD_RE = re.compile(
    r"(?i)([\"'](?:access_token|refresh_token|id_token|client_secret|code)[\"']\s*:\s*[\"'])"
    r"[^\"']+"
)
_BEARER_RE = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+")


def redact(value: Any) -> str:
    text = "" if value is None else str(value)
    text = _SECRET_PARAM_RE.sub(lambda m: f"{m.group(1)}=[redacted]", text)
    text = _SECRET_FIELD_RE.sub(lambda m: f"{m.group(1)}[redacted]", text)
    return _BEARER_RE.sub("Bearer [redacted]", text)


class SocialProviderError(Exception):
    """Raised when a platform API call fails."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        reauth: bool = False,
        rejected: bool = False,
        outcome_unknown: bool = False,
    ):
        super().__init__(redact(message))
        self.retryable = retryable
        self.reauth = reauth
        self.rejected = rejected
        self.outcome_unknown = outcome_unknown


@dataclass
class OAuthTokens:
    access_token: str
    refresh_token: Optional[str] = None
    token_secret: Optional[str] = None
    expires_at: Optional[datetime] = None
    scopes: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AccountProfile:
    external_account_id: str
    display_name: str
    username: Optional[str] = None
    avatar_url: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PublishRequest:
    file_path: str
    title: str
    caption: str
    hashtags: List[str]
    privacy_level: str = "private"
    thumbnail_path: Optional[str] = None
    public_media_url: Optional[str] = None
    account_metadata: Dict[str, Any] = field(default_factory=dict)
    on_progress: Optional[Callable[[int], None]] = None


@dataclass
class PublishResult:
    external_post_id: Optional[str]
    external_url: Optional[str]
    raw: Dict[str, Any] = field(default_factory=dict)


class SocialProvider(ABC):
    name: str = ""
    display_name: str = ""
    supported_privacy_levels: tuple[str, ...] = PRIVACY_LEVELS
    default_privacy_level: str = "private"
    needs_local_file: bool = True

    def __init__(self, session: Optional[requests.Session] = None):
        self.http = session or requests.Session()

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @property
    def uses_pkce(self) -> bool:
        return False

    @abstractmethod
    def build_authorize_url(
        self, *, state: str, redirect_uri: str, code_challenge: Optional[str] = None
    ) -> str:
        ...

    @abstractmethod
    def exchange_code(
        self, *, code: str, redirect_uri: str, code_verifier: Optional[str] = None
    ) -> OAuthTokens:
        ...

    @abstractmethod
    def refresh_tokens(self, refresh_token: str) -> OAuthTokens:
        ...

    @abstractmethod
    def list_accounts(self, access_token: str) -> List[AccountProfile]:
        """Return all accessible channels/accounts for the authorized token."""
        ...

    @abstractmethod
    def publish(
        self,
        access_token: str,
        request: PublishRequest,
        token_secret: Optional[str] = None,
    ) -> PublishResult:
        ...

    def revoke_tokens(
        self, access_token: Optional[str], refresh_token: Optional[str]
    ) -> bool:
        return False

    @staticmethod
    def _extract_error(response: requests.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return (response.text or "").strip()[:500] or f"HTTP {response.status_code}"
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict):
                message = error.get("message") or error.get("error_description")
                code = error.get("code") or error.get("type")
                return f"{message or 'Request failed'} ({code})" if code else str(message)
            if isinstance(error, str):
                desc = payload.get("error_description") or payload.get("message")
                return f"{error}: {desc}" if desc else error
            if payload.get("detail"):
                return str(payload["detail"])
            if payload.get("message"):
                return str(payload["message"])
        return str(payload)[:500]


def build_caption(caption: str, hashtags: List[str], max_length: int) -> str:
    tags = " ".join(
        f"#{tag.lstrip('#').strip()}" for tag in hashtags if tag and tag.strip("# ")
    )
    text = (caption or "").strip()
    if tags:
        text = f"{text}\n\n{tags}".strip() if text else tags
    if len(text) > max_length:
        if tags and len(tags) + 1 < max_length:
            room = max_length - len(tags) - 2
            text = f"{(caption or '').strip()[:room].rstrip()}\n\n{tags}"
        else:
            text = text[:max_length].rstrip()
    return text


@contextmanager
def ambiguous_outcome(action: str) -> Iterator[None]:
    try:
        yield
    except requests.ConnectTimeout:
        raise
    except requests.RequestException as exc:
        raise SocialProviderError(
            f"Lost contact with platform while trying to {action} ({type(exc).__name__}). {OUTCOME_UNKNOWN_MESSAGE}",
            outcome_unknown=True,
        ) from None

