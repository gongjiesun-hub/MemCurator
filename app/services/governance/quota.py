"""Daily user/tenant quotas backed by mem_usage_quotas."""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import QuotaExceededError
from app.db.models import UsageQuota


async def enforce_and_record(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    *,
    ingest_calls: int = 0,
    recall_calls: int = 0,
    llm_tokens: int = 0,
) -> None:
    """Atomically check and update today's per-user/tenant quotas."""
    if settings.quota_user_daily_tokens <= 0 and settings.quota_tenant_daily_tokens <= 0:
        return
    day = datetime.now(UTC).date()
    await session.execute(
        pg_insert(UsageQuota)
        .values(
            tenant_id=tenant_id,
            user_id=user_id,
            day=day,
            ingest_calls=0,
            recall_calls=0,
            llm_tokens=0,
        )
        .on_conflict_do_nothing(index_elements=["tenant_id", "user_id", "day"])
    )
    row = (
        await session.execute(
            select(UsageQuota)
            .where(
                UsageQuota.tenant_id == tenant_id,
                UsageQuota.user_id == user_id,
                UsageQuota.day == day,
            )
            .with_for_update()
        )
    ).scalar_one()

    new_user_tokens = int(row.llm_tokens or 0) + int(llm_tokens or 0)
    if settings.quota_user_daily_tokens > 0 and new_user_tokens > settings.quota_user_daily_tokens:
        raise QuotaExceededError("daily user token quota exceeded")
    if settings.quota_tenant_daily_tokens > 0:
        tenant_tokens = (
            await session.execute(
                select(func.coalesce(func.sum(UsageQuota.llm_tokens), 0)).where(
                    UsageQuota.tenant_id == tenant_id,
                    UsageQuota.day == day,
                )
            )
        ).scalar_one()
        if int(tenant_tokens or 0) + int(llm_tokens or 0) > settings.quota_tenant_daily_tokens:
            raise QuotaExceededError("daily tenant token quota exceeded")

    row.llm_tokens = new_user_tokens
    row.ingest_calls = int(row.ingest_calls or 0) + int(ingest_calls or 0)
    row.recall_calls = int(row.recall_calls or 0) + int(recall_calls or 0)
