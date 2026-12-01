"""Multi-account social OAuth connection and account management routes."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...config import get_settings
from ...database import get_db
from ...models import OAuthCredential, SocialAccount, User
from ...security import decrypt_secret, encrypt_secret, get_current_user
from ...social.base import SocialProviderError
from ...social.registry import get_provider, list_provider_statuses

router = APIRouter(prefix="/api/social", tags=["social"])

# Short-lived OAuth state store: state -> {user_id, platform, redirect_uri, code_verifier, expires_at}
_OAUTH_STATES: Dict[str, dict] = {}


def _redirect_uri(request: Request, platform: str) -> str:
    settings = get_settings()
    base = settings.backend_url.rstrip("/")
    return f"{base}/api/social/callback/{platform}"


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def _popup_html(message: str, *, ok: bool, platform: str, count: int = 0) -> HTMLResponse:
    color = "#a78bfa" if ok else "#f87171"
    payload = f"{{type:'social-connected',platform:'{platform}',ok:{'true' if ok else 'false'},count:{count}}}"
    script = f"try{{window.opener?.postMessage({payload},'*');}}catch(e){{}} setTimeout(()=>window.close(), 600);"
    html = (
        "<!doctype html><meta charset='utf-8'><title>Account Connection</title>"
        f"<body style='background:#090909;color:{color};font:15px system-ui;padding:32px;text-align:center'>"
        f"<p>{message}</p><script>{script if ok else ''}</script></body>"
    )
    return HTMLResponse(html, status_code=200 if ok else 400)


@router.get("/providers")
async def get_providers(current_user: User = Depends(get_current_user)):
    return {"providers": list_provider_statuses(get_settings())}


@router.get("/accounts")
async def list_connected_accounts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(SocialAccount)
        .where(SocialAccount.user_id == current_user.id, SocialAccount.is_active.is_(True))
        .order_by(SocialAccount.platform.asc(), SocialAccount.display_name.asc())
    )
    accounts = [
        {
            "id": a.id,
            "platform": a.platform,
            "external_account_id": a.external_account_id,
            "display_name": a.display_name,
            "username": a.username,
            "avatar_url": a.avatar_url,
            "needs_reauth": a.needs_reauth,
            "metadata": a.account_metadata,
            "created_at": a.created_at.isoformat(),
        }
        for a in res.scalars().all()
    ]
    return {"accounts": accounts}


@router.get("/connect/{platform}")
async def connect_platform(
    platform: str,
    request: Request,
    mode: str = "redirect",
    current_user: User = Depends(get_current_user),
):
    try:
        provider = get_provider(platform, get_settings())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not provider.is_configured:
        raise HTTPException(
            status_code=503,
            detail=f"{provider.display_name} OAuth credentials are not configured in .env",
        )

    state = secrets.token_urlsafe(24)
    redirect_uri = _redirect_uri(request, platform)
    verifier = None
    challenge = None
    if provider.uses_pkce:
        verifier, challenge = _pkce_pair()

    _OAUTH_STATES[state] = {
        "user_id": current_user.id,
        "platform": platform,
        "redirect_uri": redirect_uri,
        "code_verifier": verifier,
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=10),
    }
    url = provider.build_authorize_url(
        state=state, redirect_uri=redirect_uri, code_challenge=challenge
    )
    if mode == "json":
        return {"authorize_url": url}
    return RedirectResponse(url)


@router.get("/callback/{platform}", response_class=HTMLResponse)
async def oauth_callback(
    platform: str,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    if error or not code or not state:
        return _popup_html(f"Authorization failed: {error or 'Missing code/state'}", ok=False, platform=platform)

    state_data = _OAUTH_STATES.pop(state, None)
    if not state_data or state_data["platform"] != platform:
        return _popup_html("Invalid or expired OAuth state. Please try connecting again.", ok=False, platform=platform)
    if state_data["expires_at"] < datetime.now(timezone.utc):
        return _popup_html("OAuth session expired. Please try connecting again.", ok=False, platform=platform)

    provider = get_provider(platform, get_settings())
    try:
        tokens = await asyncio.to_thread(
            provider.exchange_code,
            code=code,
            redirect_uri=state_data["redirect_uri"],
            code_verifier=state_data["code_verifier"],
        )
        profiles = await asyncio.to_thread(provider.list_accounts, tokens.access_token)
    except SocialProviderError as exc:
        return _popup_html(f"Connection failed: {exc}", ok=False, platform=platform)
    except Exception as exc:
        return _popup_html(f"Unexpected connection error: {exc}", ok=False, platform=platform)

    user_id = state_data["user_id"]
    for profile in profiles:
        existing_res = await db.execute(
            select(SocialAccount)
            .options(selectinload(SocialAccount.credential))
            .where(
                SocialAccount.user_id == user_id,
                SocialAccount.platform == platform,
                SocialAccount.external_account_id == profile.external_account_id,
            )
        )
        account = existing_res.scalar_one_or_none()
        existing_cred = account.credential if account is not None else None
        if account is None:
            account = SocialAccount(
                user_id=user_id,
                platform=platform,
                external_account_id=profile.external_account_id,
                display_name=profile.display_name,
                username=profile.username,
                avatar_url=profile.avatar_url,
                account_metadata=profile.metadata,
                is_active=True,
                needs_reauth=False,
            )
            db.add(account)
            await db.flush()
        else:
            account.display_name = profile.display_name
            account.username = profile.username
            account.avatar_url = profile.avatar_url
            account.account_metadata = profile.metadata
            account.is_active = True
            account.needs_reauth = False

        if existing_cred is None:
            cred = OAuthCredential(
                user_id=user_id,
                social_account_id=account.id,
                encrypted_access_token=encrypt_secret(tokens.access_token) or "",
                encrypted_refresh_token=encrypt_secret(tokens.refresh_token),
                encrypted_token_secret=encrypt_secret(tokens.token_secret),
                expires_at=tokens.expires_at,
                scopes=tokens.scopes,
            )
            db.add(cred)
        else:
            existing_cred.encrypted_access_token = encrypt_secret(tokens.access_token) or ""
            if tokens.refresh_token:
                existing_cred.encrypted_refresh_token = encrypt_secret(tokens.refresh_token)
            if tokens.token_secret:
                existing_cred.encrypted_token_secret = encrypt_secret(tokens.token_secret)
            existing_cred.expires_at = tokens.expires_at
            existing_cred.scopes = tokens.scopes

    await db.commit()
    return _popup_html(
        f"Connected {len(profiles)} {provider.display_name} account(s). You can close this window.",
        ok=True,
        platform=platform,
        count=len(profiles),
    )


@router.delete("/accounts/{account_id}")
async def disconnect_account(
    account_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(SocialAccount)
        .options(selectinload(SocialAccount.credential))
        .where(SocialAccount.id == account_id, SocialAccount.user_id == current_user.id)
    )
    account = res.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Social account not found")

    if account.credential:
        try:
            provider = get_provider(account.platform, get_settings())
            access = decrypt_secret(account.credential.encrypted_access_token)
            refresh = decrypt_secret(account.credential.encrypted_refresh_token)
            await asyncio.to_thread(provider.revoke_tokens, access, refresh)
        except Exception:
            pass

    await db.delete(account)
    await db.commit()
    return {"disconnected": True}

