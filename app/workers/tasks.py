from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.db.models import Job
from app.db.session import async_session
from app.services.ingest.processor import process_window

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
