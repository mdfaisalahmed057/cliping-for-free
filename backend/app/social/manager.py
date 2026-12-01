"""Platform-independent PublishingManager and background publishing worker."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..config import get_settings
from ..database import async_session_factory
from ..models import OAuthCredential, PublishingJob, PublishingResult, SocialAccount
from ..security import decrypt_secret, encrypt_secret
from .base import PublishRequest, SocialProviderError
from .registry import get_provider

logger = logging.getLogger(__name__)

MAX_RETRY_ATTEMPTS = 4


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class PublishingManager:
    """Coordinates multi-destination publishing jobs, token refreshes, and retries."""

    @staticmethod
    async def create_job(
        db: AsyncSession,
        *,
        user_id: str,
        media_file_path: str,
        title: str,
        description: str,
        hashtags: list[str],
        privacy_level: str,
        account_ids: list[str],
        clip_id: Optional[str] = None,
        thumbnail_path: Optional[str] = None,
        scheduled_for: Optional[datetime] = None,
        idempotency_key: Optional[str] = None,
    ) -> PublishingJob:
        if idempotency_key:
            existing = await db.execute(
                select(PublishingJob)
                .options(selectinload(PublishingJob.results))
                .where(
                    PublishingJob.user_id == user_id,
                    PublishingJob.idempotency_key == idempotency_key,
                )
            )
            found = existing.scalar_one_or_none()
            if found:
                return found

        if not account_ids:
            raise ValueError("Select at least one destination account")

        acc_res = await db.execute(
            select(SocialAccount).where(
                SocialAccount.user_id == user_id,
                SocialAccount.id.in_(account_ids),
                SocialAccount.is_active.is_(True),
            )
        )
        accounts = list(acc_res.scalars().all())
        if len(accounts) != len(set(account_ids)):
            raise ValueError("One or more selected social accounts were not found or belong to another user")

        job = PublishingJob(
            user_id=user_id,
            clip_id=clip_id,
            media_file_path=media_file_path,
            thumbnail_path=thumbnail_path,
            title=title,
            description=description,
            hashtags=hashtags,
            privacy_level=privacy_level,
            status="PENDING",
            scheduled_for=_as_utc(scheduled_for),
            idempotency_key=idempotency_key,
        )
        db.add(job)
        await db.flush()

        for account in accounts:
            db.add(
                PublishingResult(
                    job_id=job.id,
                    user_id=user_id,
                    social_account_id=account.id,
                    platform=account.platform,
                    account_name=account.display_name,
                    status="PENDING",
                )
            )
        await db.commit()
        await db.refresh(job)
        loaded = await db.execute(
            select(PublishingJob)
            .options(selectinload(PublishingJob.results))
            .where(PublishingJob.id == job.id)
        )
        return loaded.scalar_one()

    @staticmethod
    async def ensure_valid_access_token(
        db: AsyncSession, account: SocialAccount, cred: OAuthCredential
    ) -> tuple[str, Optional[str]]:
        provider = get_provider(account.platform, get_settings())
        access_token = decrypt_secret(cred.encrypted_access_token) or ""
        refresh_token = decrypt_secret(cred.encrypted_refresh_token)
        token_secret = decrypt_secret(cred.encrypted_token_secret)

        expires_at = _as_utc(cred.expires_at)
        if expires_at and expires_at > _utcnow() + timedelta(seconds=60):
            return access_token, token_secret

        if not refresh_token:
            if expires_at is None and access_token:
                return access_token, token_secret
            account.needs_reauth = True
            await db.commit()
            raise SocialProviderError(
                f"{account.platform} token expired and no refresh token is stored; reconnect account",
                reauth=True,
            )

        tokens = await asyncio.to_thread(provider.refresh_tokens, refresh_token)
        cred.encrypted_access_token = encrypt_secret(tokens.access_token) or ""
        if tokens.refresh_token:
            cred.encrypted_refresh_token = encrypt_secret(tokens.refresh_token)
        cred.expires_at = tokens.expires_at
        account.needs_reauth = False
        await db.commit()
        return tokens.access_token, token_secret

    @staticmethod
    async def process_result(result_id: str) -> None:
        async with async_session_factory() as db:
            res_q = await db.execute(
                select(PublishingResult).where(PublishingResult.id == result_id)
            )
            pub_res = res_q.scalar_one_or_none()
            if not pub_res or pub_res.status in {"PUBLISHED", "CANCELLED"}:
                return

            job_q = await db.execute(
                select(PublishingJob).where(PublishingJob.id == pub_res.job_id)
            )
            job = job_q.scalar_one_or_none()
            if not job or job.status == "CANCELLED":
                pub_res.status = "CANCELLED"
                await db.commit()
                return

            acc_q = await db.execute(
                select(SocialAccount)
                .options(selectinload(SocialAccount.credential))
                .where(SocialAccount.id == pub_res.social_account_id)
            )
            account = acc_q.scalar_one_or_none()
            if not account or not account.credential:
                pub_res.status = "FAILED"
                pub_res.error_message = "Social account disconnected or missing credentials"
                await db.commit()
                await PublishingManager._sync_job_status(db, job.id)
                return

            pub_res.status = "PROCESSING"
            pub_res.attempt_count += 1
            pub_res.error_message = None
            job.status = "PROCESSING"
            await db.commit()

            provider = get_provider(account.platform, get_settings())
            settings = get_settings()

            try:
                access_token, token_secret = await PublishingManager.ensure_valid_access_token(
                    db, account, account.credential
                )
                pub_res.status = "UPLOADING"
                job.status = "UPLOADING"
                await db.commit()

                public_url: Optional[str] = None
                if not provider.needs_local_file and settings.public_media_base_url and job.clip_id:
                    base = settings.public_media_base_url.rstrip("/")
                    public_url = f"{base}/api/public/media/{job.clip_id}/{Path(job.media_file_path).name}"

                loop = asyncio.get_running_loop()

                def on_progress(pct: int) -> None:
                    async def _upd():
                        async with async_session_factory() as s2:
                            r2 = (await s2.execute(select(PublishingResult).where(PublishingResult.id == result_id))).scalar_one_or_none()
                            if r2:
                                r2.upload_progress = pct
                                await s2.commit()
                    asyncio.run_coroutine_threadsafe(_upd(), loop)

                req = PublishRequest(
                    file_path=job.media_file_path,
                    title=job.title,
                    caption=job.description,
                    hashtags=list(job.hashtags or []),
                    privacy_level=job.privacy_level,
                    thumbnail_path=job.thumbnail_path,
                    public_media_url=public_url,
                    account_metadata=dict(account.account_metadata or {}),
                    on_progress=on_progress,
                )
                outcome = await asyncio.to_thread(
                    provider.publish, access_token, req, token_secret
                )
                if not outcome.external_post_id:
                    raise SocialProviderError("Platform did not confirm a post ID")

                pub_res.status = "PUBLISHED"
                pub_res.upload_progress = 100
                pub_res.external_post_id = outcome.external_post_id
                pub_res.external_url = outcome.external_url
                pub_res.platform_metadata = outcome.raw or {}
                pub_res.next_retry_at = None
                await db.commit()
            except SocialProviderError as exc:
                if exc.reauth:
                    account.needs_reauth = True
                if exc.retryable and pub_res.attempt_count < MAX_RETRY_ATTEMPTS:
                    delay_secs = 30 * (2 ** (pub_res.attempt_count - 1))
                    pub_res.status = "PENDING"
                    pub_res.next_retry_at = _utcnow() + timedelta(seconds=delay_secs)
                    pub_res.error_message = f"Retry scheduled ({pub_res.attempt_count}/{MAX_RETRY_ATTEMPTS}): {exc}"
                else:
                    pub_res.status = "FAILED"
                    pub_res.next_retry_at = None
                    pub_res.error_message = str(exc)
                await db.commit()
            except Exception as exc:
                logger.exception("Unexpected error publishing result %s", result_id)
                pub_res.status = "FAILED"
                pub_res.next_retry_at = None
                pub_res.error_message = str(exc)
                await db.commit()

            await PublishingManager._sync_job_status(db, job.id)

    @staticmethod
    async def _sync_job_status(db: AsyncSession, job_id: str) -> None:
        job_q = await db.execute(
            select(PublishingJob)
            .options(selectinload(PublishingJob.results))
            .where(PublishingJob.id == job_id)
        )
        job = job_q.scalar_one_or_none()
        if not job:
            return
        statuses = {r.status for r in job.results}
        if not statuses:
            return
        if "UPLOADING" in statuses:
            job.status = "UPLOADING"
        elif "PROCESSING" in statuses:
            job.status = "PROCESSING"
        elif "PENDING" in statuses:
            job.status = "PENDING"
        elif statuses == {"CANCELLED"}:
            job.status = "CANCELLED"
        elif "PUBLISHED" in statuses and "FAILED" not in statuses:
            job.status = "PUBLISHED"
        elif "FAILED" in statuses and "PUBLISHED" not in statuses:
            job.status = "FAILED"
        else:
            # Partial success: some destinations published, some failed
            job.status = "PUBLISHED" if "PUBLISHED" in statuses else "FAILED"
        await db.commit()


async def publish_worker_loop(stop_event: asyncio.Event) -> None:
    """Background worker polling due publishing results."""
    logger.info("Publishing worker started")
    while not stop_event.is_set():
        try:
            now = _utcnow()
            async with async_session_factory() as db:
                stmt = (
                    select(PublishingResult.id)
                    .join(PublishingJob, PublishingResult.job_id == PublishingJob.id)
                    .where(
                        PublishingResult.status == "PENDING",
                        PublishingJob.status != "CANCELLED",
                    )
                )
                res = await db.execute(stmt)
                candidate_ids = [row[0] for row in res.all()]

                due_ids: list[str] = []
                for rid in candidate_ids:
                    r_obj = (await db.execute(select(PublishingResult).where(PublishingResult.id == rid))).scalar_one_or_none()
                    j_obj = (await db.execute(select(PublishingJob).where(PublishingJob.id == r_obj.job_id))).scalar_one_or_none() if r_obj else None
                    if not r_obj or not j_obj:
                        continue
                    sched = _as_utc(j_obj.scheduled_for)
                    retry_at = _as_utc(r_obj.next_retry_at)
                    if sched and sched > now:
                        continue
                    if retry_at and retry_at > now:
                        continue
                    due_ids.append(rid)

            for rid in due_ids:
                if stop_event.is_set():
                    break
                await PublishingManager.process_result(rid)
        except Exception:
            logger.exception("Error in publish_worker_loop")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=2.0)
        except asyncio.TimeoutError:
            pass

