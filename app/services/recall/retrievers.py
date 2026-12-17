from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Edge, Episode, Evidence, Item, Profile
from app.services.embedding.client import embedding
from app.services.recall.query import tokenize


def _lexical_enabled() -> bool:
    return (settings.lexical_engine or "pg_fts").lower() != "none"


def _time_range_clauses(column, time_from: datetime | None, time_to: datetime | None):
    clauses = []
    if time_from is not None:
        clauses.append(column >= time_from)
    if time_to is not None:
        clauses.append(column <= time_to)
    return clauses


def _evidence_base(
    tenant_id: str,
    user_id: str,
    session_id: str | None,
    valid_at: datetime | None,
    known_at: datetime | None,
    time_from: datetime | None,
    time_to: datetime | None,
):
    clauses = [
        Evidence.tenant_id == tenant_id,
        Evidence.user_id == user_id,
        Evidence.instructional.is_(False),
    ]
    if session_id:
        clauses.append(Evidence.session_id == session_id)
    if valid_at is not None:
        clauses.append(or_(Evidence.occurred_at.is_(None), Evidence.occurred_at <= valid_at))
    if known_at is not None:
        clauses.append(Evidence.recorded_at <= known_at)
    clauses.extend(
        _time_range_clauses(
            func.coalesce(Evidence.occurred_at, Evidence.created_at), time_from, time_to
        )
    )
    return clauses


def _item_base(
    tenant_id: str,
    user_id: str,
    valid_at: datetime | None,
    known_at: datetime | None,
    include_history: bool,
    time_from: datetime | None,
    time_to: datetime | None,
):
    clauses = [Item.tenant_id == tenant_id, Item.user_id == user_id]
    if include_history or valid_at is not None or known_at is not None:
        clauses.append(Item.status != "archived")
    else:
        clauses.append(Item.status == "active")
    if valid_at is not None:
        clauses.extend(
            [
                or_(Item.valid_from.is_(None), Item.valid_from <= valid_at),
                or_(Item.valid_to.is_(None), Item.valid_to > valid_at),
            ]
        )
    if known_at is not None:
        clauses.extend(
            [
                Item.recorded_at <= known_at,
                or_(Item.superseded_at.is_(None), Item.superseded_at > known_at),
            ]
        )
    expiry_at = valid_at or datetime.now(UTC)
    clauses.append(or_(Item.expires_at.is_(None), Item.expires_at > expiry_at))
    clauses.extend(
        _time_range_clauses(
            func.coalesce(Item.observed_at, Item.event_start, Item.created_at),
            time_from,
            time_to,
        )
    )
    return clauses


def _episode_base(
    tenant_id: str,
    user_id: str,
    session_id: str | None,
    valid_at: datetime | None,
    known_at: datetime | None,
    include_history: bool,
    time_from: datetime | None,
    time_to: datetime | None,
):
    clauses = [Episode.tenant_id == tenant_id, Episode.user_id == user_id]
    clauses.append(
        Episode.status != "archived" if include_history else Episode.status == "active"
    )
    if session_id:
        clauses.append(Episode.session_id == session_id)
    if valid_at is not None:
        clauses.append(or_(Episode.started_at.is_(None), Episode.started_at <= valid_at))
    if known_at is not None:
        clauses.append(Episode.created_at <= known_at)
    clauses.extend(
        _time_range_clauses(
            func.coalesce(Episode.started_at, Episode.created_at), time_from, time_to
        )
    )
    return clauses


async def search_evidence(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    query: str,
    embedding_vec: list[float] | None,
    limit: int = 40,
    session_id: str | None = None,
    valid_at: datetime | None = None,
    known_at: datetime | None = None,
    time_from: datetime | None = None,
    time_to: datetime | None = None,
) -> list[dict]:
    tokens = tokenize(query)
    out: list[dict] = []
    base = _evidence_base(tenant_id, user_id, session_id, valid_at, known_at, time_from, time_to)
    if tokens and _lexical_enabled():
        tsq = func.plainto_tsquery("simple", tokens)
        rank = func.ts_rank_cd(Evidence.search_tsv, tsq)
        stmt = (
            select(Evidence, rank.label("lex"))
            .where(*base)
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
                    "entities": [],
                    "trust": ev.trust_level,
                    "importance": 0.4,
                    "confidence": 0.8,
                    "level": 1,
                    "lex": float(lex or 0.0),
                    "tags": [],
                }
            )
    if embedding_vec:
        model_id = embedding.model_id
        dist = Evidence.embedding.cosine_distance(embedding_vec)
        stmt = (
            select(Evidence, dist.label("dist"))
            .where(*base)
            .where(Evidence.embedding.isnot(None), Evidence.embedding_model == model_id)
            .order_by(dist)
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            ev, d = row
            score = max(0.0, 1.0 - float(d or 0.0))
            out.append(
                {
                    "id": str(ev.id),
                    "kind": "evidence",
                    "content": ev.content,
                    "score": score,
                    "created_at": ev.occurred_at or ev.created_at,
                    "entities": [],
                    "trust": ev.trust_level,
                    "importance": 0.4,
                    "confidence": 0.8,
                    "level": 1,
                    "sem": score,
                    "tags": [],
                }
            )
    return _dedup(out)


async def search_items(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    query: str,
    embedding_vec: list[float] | None,
    limit: int = 40,
    valid_at: datetime | None = None,
    known_at: datetime | None = None,
    include_history: bool = False,
    time_from: datetime | None = None,
    time_to: datetime | None = None,
) -> list[dict]:
    tokens = tokenize(query)
    out: list[dict] = []
    base = _item_base(
        tenant_id, user_id, valid_at, known_at, include_history, time_from, time_to
    )
    if tokens and _lexical_enabled():
        tsq = func.plainto_tsquery("simple", tokens)
        rank = func.ts_rank_cd(Item.search_tsv, tsq)
        stmt = (
            select(Item, rank.label("lex"))
            .where(*base)
            .where(Item.search_tsv.op("@@")(tsq))
            .order_by(rank.desc())
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            item, lex = row
            out.append(_item_dict(item, float(lex or 0.0), "lex"))
    if embedding_vec:
        model_id = embedding.model_id
        dist = Item.embedding.cosine_distance(embedding_vec)
        stmt = (
            select(Item, dist.label("dist"))
            .where(*base)
            .where(Item.embedding.isnot(None), Item.embedding_model == model_id)
            .order_by(dist)
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            item, d = row
            score = max(0.0, 1.0 - float(d or 0.0))
            out.append(_item_dict(item, score, "sem"))

    if settings.feature_graph and out:
        seed_ids = [c["id"] for c in out[: min(10, len(out))]]
        seed_uuids = []
        for seed in seed_ids:
            try:
                seed_uuids.append(uuid.UUID(seed))
            except ValueError:
                continue
        edges = []
        if seed_uuids:
            edges = (
                await session.execute(
                    select(Edge).where(
                        Edge.tenant_id == tenant_id,
                        Edge.user_id == user_id,
                        Edge.type == "related",
                        Edge.src_type == "item",
                        Edge.dst_type == "item",
                        or_(Edge.src_id.in_(seed_uuids), Edge.dst_id.in_(seed_uuids)),
                    ).limit(50)
                )
            ).scalars().all()
        if edges:
            neighbor_ids: set[uuid.UUID] = set()
            seed_set = set(seed_ids)
            for edge in edges:
                sid, did = str(edge.src_id), str(edge.dst_id)
                if sid in seed_set:
                    neighbor_ids.add(edge.dst_id)
                if did in seed_set:
                    neighbor_ids.add(edge.src_id)
            neighbor_ids -= set(seed_uuids)
            if neighbor_ids:
                neighbor_rows = (
                    await session.execute(
                        select(Item).where(*base, Item.id.in_(neighbor_ids)).limit(limit)
                    )
                ).scalars().all()
                for item in neighbor_rows:
                    candidate = _item_dict(item, 0.01, "graph")
                    candidate["graph"] = True
                    out.append(candidate)

    return _dedup(out)


async def search_episodes(
    session: AsyncSession,
    tenant_id: str,
    user_id: str,
    query: str,
    embedding_vec: list[float] | None,
    limit: int = 15,
    session_id: str | None = None,
    valid_at: datetime | None = None,
    known_at: datetime | None = None,
    include_history: bool = False,
    time_from: datetime | None = None,
    time_to: datetime | None = None,
) -> list[dict]:
    tokens = tokenize(query)
    out: list[dict] = []
    base = _episode_base(
        tenant_id,
        user_id,
        session_id,
        valid_at,
        known_at,
        include_history,
        time_from,
        time_to,
    )
    if tokens and _lexical_enabled():
        tsq = func.plainto_tsquery("simple", tokens)
        rank = func.ts_rank_cd(Episode.search_tsv, tsq)
        stmt = (
            select(Episode, rank.label("lex"))
            .where(*base)
            .where(Episode.search_tsv.op("@@")(tsq))
            .order_by(rank.desc())
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            ep, lex = row
            out.append(_episode_dict(ep, float(lex or 0.0), "lex"))
    if embedding_vec:
        model_id = embedding.model_id
        dist = Episode.embedding.cosine_distance(embedding_vec)
        stmt = (
            select(Episode, dist.label("dist"))
            .where(*base)
            .where(Episode.embedding.isnot(None), Episode.embedding_model == model_id)
            .order_by(dist)
            .limit(limit)
        )
        for row in (await session.execute(stmt)).all():
            ep, d = row
            score = max(0.0, 1.0 - float(d or 0.0))
            out.append(_episode_dict(ep, score, "sem"))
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
        "tags": item.tags or [],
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
        "tags": ep.topics or [],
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
