from __future__ import annotations

import logging
import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from app.core.config import settings
from app.db.models import Item, Job, Window
from app.db.models import Session as MemSession
from app.db.session import async_session
from app.services.governance.dreaming import run_dreaming
from app.services.ingest.processor import enqueue_job, process_window

logger = logging.getLogger(__name__)


async def process_window_job(ctx, job_id: str) -> bool:
    async with async_session() as session:
        return await process_window(session, job_id)


async def reconcile_jobs(ctx) -> int:
    """Backup path: pick DB-queued jobs even if the Redis enqueue was lost."""
    now = datetime.now(UTC)
    async with async_session() as session:
        jobs = (
            await session.execute(
                select(Job)
                .where(Job.status == "queued", Job.run_after <= now)
                .order_by(Job.created_at)
                .limit(20)
            )
        ).scalars().all()
        ids = [str(j.id) for j in jobs]
    count = 0
    for job_id in ids:
        async with async_session() as session:
            if await process_window(session, job_id):
                count += 1
    if count:
        logger.info("reconciler processed %s jobs", count)
    return count


async def flush_idle_sessions(ctx) -> int:
    """Flush buffered conversation windows for sessions idle past the threshold."""
    cutoff = datetime.now(UTC) - timedelta(seconds=settings.ingest_idle_seconds)
    job_ids: list[str] = []
    async with async_session() as session:
        session_ids = (
            await session.execute(
                select(MemSession.id)
                .where(
                    MemSession.status == "open",
                    MemSession.last_seq > MemSession.extracted_seq,
                    MemSession.last_activity_at <= cutoff,
                )
                .order_by(MemSession.last_activity_at)
                .limit(100)
            )
        ).scalars().all()

    for session_id in session_ids:
        async with async_session() as session:
            try:
                async with session.begin():
                    row = (
                        await session.execute(
                            select(MemSession)
                            .where(MemSession.id == session_id)
                            .with_for_update(skip_locked=True)
                        )
                    ).scalar_one_or_none()
                    if (
                        not row
                        or row.last_seq <= row.extracted_seq
                        or row.last_activity_at > cutoff
                    ):
                        continue
                    start = row.extracted_seq + 1
                    end = row.last_seq
                    window = (
                        await session.execute(
                            select(Window)
                            .where(
                                Window.tenant_id == row.tenant_id,
                                Window.session_id == row.session_id,
                                Window.start_seq == start,
                                Window.status.in_(("pending", "failed")),
                            )
                            .order_by(Window.created_at.desc())
                            .limit(1)
                        )
                    ).scalar_one_or_none()
                    if window:
                        window.end_seq = max(window.end_seq, end)
                        job = (
                            await session.execute(
                                select(Job).where(
                                    Job.tenant_id == row.tenant_id,
                                    Job.window_id == window.id,
                                )
                            )
                        ).scalar_one_or_none()
                        if job is None:
                            job = Job(
                                tenant_id=row.tenant_id,
                                user_id=row.user_id,
                                type="extract_window",
                                job_key=f"window:{window.id}",
                                window_id=window.id,
                                payload={"scenario": row.scenario, "extract_levels": ["L2", "L3"]},
                            )
                            session.add(job)
                        elif job.status == "dead":
                            job.status = "queued"
                            job.attempts = 0
                            job.last_error = None
                    else:
                        window = Window(
                            tenant_id=row.tenant_id,
                            session_id=row.session_id,
                            user_id=row.user_id,
                            start_seq=start,
                            end_seq=end,
                        )
                        session.add(window)
                        await session.flush()
                        job = Job(
                            tenant_id=row.tenant_id,
                            user_id=row.user_id,
                            type="extract_window",
                            job_key=f"window:{window.id}",
                            window_id=window.id,
                            payload={"scenario": row.scenario, "extract_levels": ["L2", "L3"]},
                        )
                        session.add(job)
                    row.flush_seq = end
                    await session.flush()
                    job_ids.append(str(job.id))
            except Exception:
                logger.exception("flush_idle_sessions failed for session=%s", session_id)

    for job_id in job_ids:
        await enqueue_job(job_id)
    if job_ids:
        logger.info("flushed %s idle session windows", len(job_ids))
    return len(job_ids)


async def decay_and_archive(ctx) -> int:
    """Mark expired plans stale and archive low-value old memories."""
    now = datetime.now(UTC)
    archived = 0
    async with async_session() as session:
        await session.execute(
            update(Item)
            .where(
                Item.status == "active",
                Item.expires_at.is_not(None),
                Item.expires_at < now,
            )
            .values(status="stale")
        )
        rows = (
            await session.execute(
                select(Item).where(
                    Item.status == "active",
                    Item.kind != "profile_trait",
                    Item.pinned.is_(False),
                    Item.importance < settings.decay_min_importance,
                    Item.access_count < 2,
                    func.coalesce(Item.last_reinforced_at, Item.created_at)
                    < now - timedelta(days=settings.decay_archive_min_days),
                )
            )
        ).scalars().all()
        for item in rows:
            reference = item.last_reinforced_at or item.created_at or now
            age_days = max(0.0, (now - reference).total_seconds() / 86400.0)
            stability = (
                settings.decay_s0_days
                * (
                    1
                    + 0.8 * float(item.importance or 0.5)
                    + 0.5 * math.log1p(float(item.access_count or 0))
                )
                * max(0.1, float(item.stability or 1.0))
            )
            retention = math.exp(-age_days / max(1.0, stability))
            item.decay_score = retention
            if retention < settings.decay_archive_threshold:
                item.status = "archived"
                archived += 1
        await session.commit()
    if archived:
        logger.info("archived %s low-retention memories", archived)
    return archived


async def dream_consolidate(ctx) -> int:
    """Periodic L4/L5 consolidation for active users when feature flags are on."""
    if not settings.feature_themes and not settings.feature_playbooks:
        return 0
    async with async_session() as session:
        pairs = (
            await session.execute(
                select(Item.tenant_id, Item.user_id)
                .where(Item.status == "active", Item.level == 2)
                .group_by(Item.tenant_id, Item.user_id)
                .limit(100)
            )
        ).all()
    total = 0
    for tenant_id, user_id in pairs:
        async with async_session() as session:
            try:
                async with session.begin():
                    total += await run_dreaming(session, tenant_id, user_id)
            except Exception:
                logger.exception("dreaming failed for %s/%s", tenant_id, user_id)
    if total:
        logger.info("dreaming created %s L4/L5 items", total)
    return total
