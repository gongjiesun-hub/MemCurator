"""Periodic cross-session consolidation (Dreaming): L2/L3 -> L4 themes / L5 playbooks."""
from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.ids import make_dedup_key, sha256_text
from app.db.models import Episode, Item
from app.services.embedding.client import embedding
from app.services.ingest.indexer import tokenize
from app.services.llm.client import llm

logger = logging.getLogger(__name__)

DREAM_SYSTEM = """你是长期记忆归纳器。只依据给定的 L2 记忆与 L3 片段摘要做跨会话归纳，不要使用外部知识，不要编造。
只输出 JSON：
{
  "themes": [{"title": "...", "content": "...", "evidence_ids": ["..."]}],
  "playbooks": [{"title": "...", "content": "...", "evidence_ids": ["..."]}]
}
"""


async def run_dreaming(session: AsyncSession, tenant_id: str, user_id: str) -> int:
    """Generate L4 themes and (work/coding only) L5 playbooks for one user."""
    if not settings.feature_themes and not settings.feature_playbooks:
        return 0
    if not llm.enabled:
        return 0
    items = (
        await session.execute(
            select(Item)
            .where(
                Item.tenant_id == tenant_id,
                Item.user_id == user_id,
                Item.status == "active",
                Item.level == 2,
                Item.kind != "profile_trait",
            )
            .order_by(Item.observed_at.desc())
            .limit(80)
        )
    ).scalars().all()
    episodes = (
        await session.execute(
            select(Episode)
            .where(
                Episode.tenant_id == tenant_id,
                Episode.user_id == user_id,
                Episode.status == "active",
            )
            .order_by(Episode.started_at.desc())
            .limit(30)
        )
    ).scalars().all()
    if not items and not episodes:
        return 0
    scenarios = {str(i.scenario or "chat") for i in items}
    allow_playbooks = settings.feature_playbooks and bool(scenarios & {"work", "coding"})
    lines = []
    for item in items:
        lines.append(f"[item:{item.id}] {item.content}")
    for ep in episodes:
        lines.append(f"[episode:{ep.id}] {ep.title}: {ep.summary[:600]}")
    prompt = (
        f"用户：{user_id}\n"
        + ("请归纳跨会话主题（themes）。\n" if settings.feature_themes else "")
        + ("请归纳可复用技能/经验（playbooks）。\n" if allow_playbooks else "playbooks 返回空数组。\n")
        + "材料：\n" + "\n".join(lines)
    )
    result = await llm.chat_json(DREAM_SYSTEM, prompt, model=settings.judge_model)
    if not isinstance(result, dict):
        return 0
    created = 0
    themes = result.get("themes") if settings.feature_themes else []
    playbooks = result.get("playbooks") if allow_playbooks else []
    for level, kind, rows in ((4, "theme", themes), (5, "playbook", playbooks)):
        if not isinstance(rows, list):
            continue
        for raw in rows[:10]:
            if not isinstance(raw, dict):
                continue
            content = str(raw.get("content") or "").strip()
            title = str(raw.get("title") or content[:60]).strip()
            if not content or not title:
                continue
            scenario = "work" if kind == "playbook" else "chat"
            dedup_key = make_dedup_key(tenant_id, user_id, str(level), kind, title)
            existing = (
                await session.execute(
                    select(Item).where(
                        Item.tenant_id == tenant_id,
                        Item.user_id == user_id,
                        Item.dedup_key == dedup_key,
                        Item.status == "active",
                    )
                )
            ).scalar_one_or_none()
            now = datetime.now(UTC)
            if existing and existing.content == content:
                continue
            if existing:
                existing.status = "superseded"
                existing.valid_to = now
                existing.superseded_at = now
            try:
                vec = await embedding.embed_one(content)
            except Exception:
                vec = None
            new_item = Item(
                tenant_id=tenant_id,
                user_id=user_id,
                level=level,
                kind=kind,
                scenario=scenario,
                title=title[:120],
                content=content,
                structured={
                    "evidence_ids": [str(x) for x in (raw.get("evidence_ids") or [])][:20]
                },
                key_facts=[],
                cardinality="multi",
                entities=[],
                source_type="system_derived",
                trust_level="high",
                importance=0.7,
                confidence=0.7,
                status="active",
                observed_at=now,
                recorded_at=now,
                valid_from=now,
                content_hash=sha256_text(content),
                dedup_key=dedup_key,
                source_refs=[],
                search_tsv=func.to_tsvector("simple", tokenize(content)),
                embedding=vec,
                embedding_model=embedding.model_id if vec is not None else None,
            )
            session.add(new_item)
            if existing:
                await session.flush()
                existing.superseded_by_id = new_item.id
                new_item.supersedes_id = existing.id
            created += 1
    await session.flush()
    return created
