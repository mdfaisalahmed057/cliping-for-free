"""Dashboard summary metrics and recent activity."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...models import Clip, Project, PublishingResult, SocialAccount, User
from ...security import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
async def dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    uid = current_user.id

    total_projects = (
        await db.execute(select(func.count(Project.id)).where(Project.user_id == uid))
    ).scalar() or 0
    total_clips = (
        await db.execute(select(func.count(Clip.id)).where(Clip.user_id == uid))
    ).scalar() or 0
    published_clips = (
        await db.execute(
            select(func.count(PublishingResult.id)).where(
                PublishingResult.user_id == uid, PublishingResult.status == "PUBLISHED"
            )
        )
    ).scalar() or 0
    failed_jobs = (
        await db.execute(
            select(func.count(PublishingResult.id)).where(
                PublishingResult.user_id == uid, PublishingResult.status == "FAILED"
            )
        )
    ).scalar() or 0
    connected_accounts = (
        await db.execute(
            select(func.count(SocialAccount.id)).where(
                SocialAccount.user_id == uid, SocialAccount.is_active.is_(True)
            )
        )
    ).scalar() or 0

    recent_projects_res = await db.execute(
        select(Project)
        .where(Project.user_id == uid)
        .order_by(Project.created_at.desc())
        .limit(5)
    )
    recent_projects = [
        {
            "id": p.id,
            "title": p.title,
            "status": p.status,
            "progress_message": p.progress_message,
            "progress_pct": p.progress_pct,
            "created_at": p.created_at.isoformat(),
        }
        for p in recent_projects_res.scalars().all()
    ]

    recent_pub_res = await db.execute(
        select(PublishingResult)
        .where(PublishingResult.user_id == uid)
        .order_by(PublishingResult.updated_at.desc())
        .limit(8)
    )
    recent_publishing = [
        {
            "id": r.id,
            "job_id": r.job_id,
            "platform": r.platform,
            "account_name": r.account_name,
            "status": r.status,
            "external_url": r.external_url,
            "error_message": r.error_message,
            "updated_at": r.updated_at.isoformat(),
        }
        for r in recent_pub_res.scalars().all()
    ]

    return {
        "totals": {
            "projects": total_projects,
            "clips": total_clips,
            "published": published_clips,
            "failed": failed_jobs,
            "connected_accounts": connected_accounts,
        },
        "recent_projects": recent_projects,
        "recent_publishing": recent_publishing,
    }

