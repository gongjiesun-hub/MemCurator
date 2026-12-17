"""Basic dedup / supersede / graph-link / profile rendering helpers."""
from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.ids import make_dedup_key, sha256_text
from app.db.models import Edge, Item, Profile
from app.services.embedding.client import embedding
from app.services.ingest.indexer import tokenize

logger = logging.getLogger(__name__)


async def _upsert_trait(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: str,
    atom: dict,
    source_refs: list[dict],
    scenario: str = "chat",
    embedding_vec: list[float] | None = None,
) -> Item:
    trait_key = atom.get("fact_key") or f"{atom.get('kind')}:{str(atom.get('title', ''))[:30]}"
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"{tenant_id}|{user_id}|trait|{trait_key}"},
    )
    old = (
        await session.execute(
            select(Item).where(
                Item.tenant_id == tenant_id,
                Item.user_id == user_id,
                Item.kind == "profile_trait",
                Item.fact_key == trait_key,
                Item.status == "active",
            )
        )
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    if old:
        old.status = "superseded"
        old.valid_to = now
        old.superseded_at = now
    trait = Item(
        tenant_id=tenant_id,
        user_id=user_id,
        level=2,
        kind="profile_trait",
        scenario=scenario,
        title=str(atom.get("title", ""))[:80],
        content=str(atom.get("content", "")),
        structured={"trait_key": trait_key},
        key_facts=[str(atom.get("content", ""))[:200]],
        fact_key=trait_key,
        cardinality="single",
        entities=atom.get("entities", []),
        source_type="system_derived",
        trust_level="high",
        importance=float(atom.get("importance") or 0.5),
        confidence=float(atom.get("confidence") or 0.7),
        status="active",
        observed_at=now,
        recorded_at=now,
        valid_from=now,
        source_refs=source_refs,
        content_hash=sha256_text(str(atom.get("content", ""))),
        dedup_key=make_dedup_key(
            tenant_id, user_id, "2", "profile_trait", trait_key
        ),
        search_tsv=func.to_tsvector("simple", tokenize(str(atom.get("content", "")))),
        embedding=embedding_vec,
        embedding_model=embedding.model_id if embedding_vec is not None else None,
    )
    session.add(trait)
    await session.flush()
    if old:
        old.superseded_by_id = trait.id
        trait.supersedes_id = old.id
    return trait


async def insert_atom(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: str,
    atom: dict,
    scenario: str,
    window_id: str,
    source_refs: list[dict],
    embedding_vec: list[float] | None = None,
) -> Item:
    normalized = " ".join(str(atom.get("content", "")).split()).lower()
    dedup_key = make_dedup_key(tenant_id, user_id, "2", str(atom.get("kind")), normalized)
    content_hash = sha256_text(normalized)
    now = datetime.now(UTC)

    existing = (
        await session.execute(
            select(Item).where(
                Item.tenant_id == tenant_id,
                Item.user_id == user_id,
                Item.status == "active",
                Item.dedup_key == dedup_key,
                Item.kind != "profile_trait",
            )
        )
    ).scalar_one_or_none()
    if existing:
        refs = list(existing.source_refs or [])
        refs.extend(source_refs)
        existing.source_refs = refs
        existing.importance = max(existing.importance, float(atom.get("importance") or 0.5))
        return existing

    fact_key = atom.get("fact_key")
    cardinality = atom.get("cardinality") or "multi"
    old_id = None
    if fact_key and cardinality == "single":
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": f"{tenant_id}|{user_id}|{fact_key}"},
        )
        old = (
            await session.execute(
                select(Item).where(
                    Item.tenant_id == tenant_id,
                    Item.user_id == user_id,
                    Item.fact_key == fact_key,
                    Item.status == "active",
                    Item.cardinality == "single",
                    Item.kind != "profile_trait",
                )
            )
        ).scalar_one_or_none()
        if old:
            old_id = old.id
            old.status = "superseded"
            old.valid_to = now
            old.superseded_at = now

    item = Item(
        tenant_id=tenant_id,
        user_id=user_id,
        level=2,
        kind=atom.get("kind") or "fact",
        scenario=scenario,
        title=(atom.get("title") or str(atom.get("content", ""))[:60]),
        content=str(atom.get("content", "")),
        structured={"entities": atom.get("entities", [])},
        key_facts=[str(atom.get("content", ""))[:200]],
        fact_key=fact_key,
        cardinality=cardinality,
        entities=atom.get("entities", []),
        source_type="system_derived",
        trust_level="high",
        importance=float(atom.get("importance") or 0.5),
        confidence=float(atom.get("confidence") or 0.7),
        status="active",
        observed_at=now,
        recorded_at=now,
        valid_from=now,
        content_hash=content_hash,
        dedup_key=dedup_key,
        source_refs=source_refs,
        supersedes_id=old_id,
        search_tsv=func.to_tsvector("simple", tokenize(str(atom.get("content", "")))),
        embedding=embedding_vec,
        embedding_model=embedding.model_id if embedding_vec is not None else None,
        extractor_version="fallback-v1",
    )
    session.add(item)
    await session.flush()

    if old_id:
        old = (await session.execute(select(Item).where(Item.id == old_id))).scalar_one_or_none()
        if old:
            old.superseded_by_id = item.id

    if settings.feature_profile and atom.get("kind") in ("preference", "identity_fact"):
        await _upsert_trait(
            session,
            tenant_id=tenant_id,
            user_id=user_id,
            atom=atom,
            source_refs=source_refs,
            scenario=scenario,
            embedding_vec=embedding_vec,
        )
    return item


async def link_related(session: AsyncSession, item: Item) -> None:
    if not settings.feature_graph or not item.entities:
        return
    names = set(item.entities)
    recent = (
        await session.execute(
            select(Item).where(
                Item.tenant_id == item.tenant_id,
                Item.user_id == item.user_id,
                Item.status == "active",
                Item.id != item.id,
            ).order_by(Item.created_at.desc()).limit(50)
        )
    ).scalars().all()
    for other in recent:
        overlap = names & set(other.entities or [])
        if not overlap:
            continue
        exists = (
            await session.execute(
                select(Edge).where(
                    Edge.tenant_id == item.tenant_id,
                    Edge.src_type == "item",
                    Edge.src_id == item.id,
                    Edge.dst_type == "item",
                    Edge.dst_id == other.id,
                    Edge.type == "related",
                )
            )
        ).scalar_one_or_none()
        if not exists:
            session.add(
                Edge(
                    tenant_id=item.tenant_id,
                    user_id=item.user_id,
                    src_type="item",
                    src_id=item.id,
                    dst_type="item",
                    dst_id=other.id,
                    type="related",
                    confidence=min(0.9, 0.4 + 0.1 * len(overlap)),
                    meta={"shared_entities": list(overlap)},
                )
            )


async def render_profile(session: AsyncSession, tenant_id: str, user_id: str) -> None:
    if not settings.feature_profile:
        return
    traits = (
        await session.execute(
            select(Item).where(
                Item.tenant_id == tenant_id,
                Item.user_id == user_id,
                Item.kind == "profile_trait",
                Item.status == "active",
            ).order_by(Item.importance.desc()).limit(30)
        )
    ).scalars().all()
    profile = (
        await session.execute(
            select(Profile).where(Profile.tenant_id == tenant_id, Profile.user_id == user_id)
        )
    ).scalar_one_or_none()
    if not traits:
        if profile:
            profile.version += 1
            profile.content = ""
            profile.trait_ids = []
        return
    content = "\n".join(f"- {t.content}" for t in traits)
    if profile:
        profile.version += 1
        profile.content = content
        profile.trait_ids = [str(t.id) for t in traits]
    else:
        session.add(
            Profile(
                tenant_id=tenant_id,
                user_id=user_id,
                version=1,
                content=content,
                trait_ids=[str(t.id) for t in traits],
            )
        )
