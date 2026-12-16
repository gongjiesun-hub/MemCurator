from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Episode, Evidence, Item, Profile
from app.services.recall.query import tokenize


def _base_evidence(tenant_id: str, user_id: str, session_id: str | None):
    clauses = [
        Evidence.tenant_id == tenant_id,
        Evidence.user_id == user_id,
    ]
    if session_id:
        clauses.append(Evidence.session_id == session_id)
    return clauses


async def search_evidence(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    query: str,
    embedding: list[float] | None,
    limit: int = 50,
    session_id: str | None = None,
) -> list[dict]:
    tokens = tokenize(query)
    out: list[dict] = []
    if tokens:
        tsq = func.plainto_tsquery("simple", tokens)
        rank = func.ts_rank_cd(Evidence.search_tsv, tsq)
        stmt = (
            select(Evidence, rank.label("lex"))
            .where(*_base_evidence(tenant_id, user_id, session_id))
            .where(Evidence.search_tsv.op("@@")(tsq))
            .order_by(rank.desc())
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            ev, lex = row
            out.append(
                {
                    "id": str(ev.id),
                    "kind": "evidence",
                    "content": ev.content,
                    "score": float(lex or 0.0),
                    "created_at": ev.occurred_at or ev.created_at,
                    "entities": ev.content,
                    "trust": ev.trust_level,
                    "importance": 0.4,
                    "confidence": 0.8,
                    "level": 1,
                    "lex": float(lex or 0.0),
                }
            )
    if embedding:
        dist = Evidence.embedding.cosine_distance(embedding)
        stmt = (
            select(Evidence, dist.label("dist"))
            .where(*_base_evidence(tenant_id, user_id, session_id))
            .where(Evidence.embedding.isnot(None))
            .order_by(dist)
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            ev, d = row
            out.append(
                {
                    "id": str(ev.id),
                    "kind": "evidence",
                    "content": ev.content,
                    "score": max(0.0, 1.0 - float(d or 0.0)),
                    "created_at": ev.occurred_at or ev.created_at,
                    "entities": ev.content,
                    "trust": ev.trust_level,
                    "importance": 0.4,
                    "confidence": 0.8,
                    "level": 1,
                    "sem": max(0.0, 1.0 - float(d or 0.0)),
                }
            )
    return _dedup(out)


async def search_items(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    query: str,
    embedding: list[float] | None,
    limit: int = 50,
) -> list[dict]:
    tokens = tokenize(query)
    out: list[dict] = []
    if tokens:
        tsq = func.plainto_tsquery("simple", tokens)
        rank = func.ts_rank_cd(Item.search_tsv, tsq)
        stmt = (
            select(Item, rank.label("lex"))
            .where(
                Item.tenant_id == tenant_id,
                Item.user_id == user_id,
                Item.status == "active",
                Item.search_tsv.op("@@")(tsq),
            )
            .order_by(rank.desc())
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            item, lex = row
            out.append(_item_dict(item, float(lex or 0.0), "lex"))
    if embedding:
        dist = Item.embedding.cosine_distance(embedding)
        stmt = (
            select(Item, dist.label("dist"))
            .where(
                Item.tenant_id == tenant_id,
                Item.user_id == user_id,
                Item.status == "active",
                Item.embedding.isnot(None),
            )
            .order_by(dist)
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            item, d = row
            out.append(_item_dict(item, max(0.0, 1.0 - float(d or 0.0)), "sem"))
    return _dedup(out)


async def search_episodes(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    query: str,
    embedding: list[float] | None,
    limit: int = 20,
) -> list[dict]:
    tokens = tokenize(query)
    out: list[dict] = []
    if tokens:
        tsq = func.plainto_tsquery("simple", tokens)
        rank = func.ts_rank_cd(Episode.search_tsv, tsq)
        stmt = (
            select(Episode, rank.label("lex"))
            .where(
                Episode.tenant_id == tenant_id,
                Episode.user_id == user_id,
                Episode.status == "active",
                Episode.search_tsv.op("@@")(tsq),
            )
            .order_by(rank.desc())
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            ep, lex = row
            out.append(_episode_dict(ep, float(lex or 0.0), "lex"))
    if embedding:
        dist = Episode.embedding.cosine_distance(embedding)
        stmt = (
            select(Episode, dist.label("dist"))
            .where(
                Episode.tenant_id == tenant_id,
                Episode.user_id == user_id,
                Episode.status == "active",
                Episode.embedding.isnot(None),
            )
            .order_by(dist)
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            ep, d = row
            out.append(_episode_dict(ep, max(0.0, 1.0 - float(d or 0.0)), "sem"))
    return _dedup(out)


async def get_profile(session: AsyncSession, tenant_id: str, user_id: str) -> dict | None:
    profile = (
        await session.execute(
            select(Profile).where(Profile.tenant_id == tenant_id, Profile.user_id == user_id)
        )
    ).scalar_one_or_none()
    if not profile:
        return None
    return {"content": profile.content, "version": profile.version}


def _item_dict(item: Item, score: float, channel: str) -> dict:
    return {
        "id": str(item.id),
        "kind": "item",
        "content": item.content,
        "score": score,
        "created_at": item.observed_at or item.created_at,
        "entities": item.entities or [],
        "trust": item.trust_level,
        "importance": item.importance,
        "confidence": item.confidence,
        "level": item.level,
        "title": item.title,
        "source_refs": item.source_refs or [],
        channel: score,
    }


def _episode_dict(ep: Episode, score: float, channel: str) -> dict:
    return {
        "id": str(ep.id),
        "kind": "episode",
        "content": ep.summary or ep.title,
        "score": score,
        "created_at": ep.started_at or ep.created_at,
        "entities": ep.entities or [],
        "trust": ep.trust_level,
        "importance": ep.importance,
        "confidence": ep.confidence,
        "level": 3,
        "title": ep.title,
        "session_id": ep.session_id,
        "start_seq": ep.start_seq,
        "end_seq": ep.end_seq,
        channel: score,
    }


def _dedup(items: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for item in items:
        key = item["id"]
        if key not in seen or item["score"] > seen[key]["score"]:
            seen[key] = item
    return list(seen.values())
