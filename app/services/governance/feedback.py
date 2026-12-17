"""Apply memory feedback signals to recalled L2+ items."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ids import make_dedup_key, sha256_text
from app.db.models import Item
from app.services.embedding.client import embedding
from app.services.ingest.indexer import tokenize


def _uuid_list(values: list[str]) -> list[uuid.UUID]:
    parsed: list[uuid.UUID] = []
    for value in values or []:
        try:
            parsed.append(uuid.UUID(str(value)))
        except (ValueError, TypeError):
            continue
    return parsed


async def apply_feedback(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    *,
    memory_ids: list[str],
    signal: str,
    corrected_content: str | None = None,
) -> int:
    ids = _uuid_list(memory_ids)
    if not ids:
        return 0
    items = (
        await session.execute(
            select(Item).where(
                Item.tenant_id == tenant_id,
                Item.user_id == user_id,
                Item.id.in_(ids),
            )
        )
    ).scalars().all()
    now = datetime.now(UTC)
    changed = 0
    for item in items:
        if signal in ("cited", "helpful"):
            item.access_count = int(item.access_count or 0) + 1
            item.last_accessed_at = now
            item.last_reinforced_at = now
            item.reinforcement_count = int(item.reinforcement_count or 0) + 1
            item.stability = min(3.0, float(item.stability or 1.0) + 0.1)
            item.importance = min(1.0, float(item.importance or 0.5) + 0.02)
            item.trust_level = "high"
        elif signal == "wrong":
            item.confidence = max(0.05, float(item.confidence or 0.7) * 0.5)
            item.importance = max(0.0, float(item.importance or 0.5) - 0.1)
        elif signal == "outdated":
            if item.status == "active":
                item.status = "stale"
                item.valid_to = now
                item.superseded_at = now
        elif signal == "ignored":
            item.importance = max(0.0, float(item.importance or 0.5) - 0.01)
        elif signal == "correction" and corrected_content:
            try:
                corrected_vec = await embedding.embed_one(corrected_content)
            except Exception:
                corrected_vec = None
            new_item = Item(
                tenant_id=item.tenant_id,
                user_id=item.user_id,
                agent_id=item.agent_id,
                scope=item.scope,
                visibility=item.visibility,
                level=item.level,
                kind=item.kind,
                scenario=item.scenario,
                title=corrected_content[:80],
                content=corrected_content,
                structured={"corrected_from": str(item.id)},
                key_facts=[corrected_content[:200]],
                fact_key=item.fact_key,
                cardinality=item.cardinality,
                entities=item.entities or [],
                source_type="user_direct",
                trust_level="high",
                importance=item.importance,
                confidence=1.0,
                status="active",
                observed_at=now,
                recorded_at=now,
                valid_from=now,
                content_hash=sha256_text(corrected_content),
                dedup_key=make_dedup_key(
                    item.tenant_id, item.user_id, str(item.level), item.kind, corrected_content
                ),
                source_refs=item.source_refs or [],
                supersedes_id=item.id,
                search_tsv=func.to_tsvector("simple", tokenize(corrected_content)),
                embedding=corrected_vec,
                embedding_model=embedding.model_id if corrected_vec is not None else None,
            )
            session.add(new_item)
            await session.flush()
            item.status = "superseded"
            item.valid_to = now
            item.superseded_at = now
            item.superseded_by_id = new_item.id
        changed += 1
    return changed
