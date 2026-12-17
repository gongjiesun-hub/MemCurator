"""Window extraction processor used by the worker and optional inline mode."""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import Episode, Evidence, Job, Window
from app.db.models import Session as MemSession
from app.services.embedding.client import embedding
from app.services.governance.dedup import insert_atom, link_related, render_profile
from app.services.ingest.extractor import extract_atoms
from app.services.ingest.indexer import tokenize

logger = logging.getLogger(__name__)


async def process_window(session: AsyncSession, job_id: str) -> bool:
    job = (
        await session.execute(select(Job).where(Job.id == job_id).with_for_update())
    ).scalar_one_or_none()
    if not job or job.status not in ("queued", "failed"):
        return False

    job.status = "running"
    job.stage = "load"
    job.attempts += 1
    job.lease_expires_at = datetime.now(UTC) + timedelta(minutes=5)
    job.heartbeat_at = datetime.now(UTC)
    await session.commit()

    try:
        window = (
            await session.execute(select(Window).where(Window.id == job.window_id))
        ).scalar_one_or_none()
        if not window:
            raise RuntimeError("window not found")
        evidence = (
            await session.execute(
                select(Evidence)
                .where(
                    Evidence.tenant_id == window.tenant_id,
                    Evidence.user_id == window.user_id,
                    Evidence.session_id == window.session_id,
                    Evidence.seq >= window.start_seq,
                    Evidence.seq <= window.end_seq,
                )
                .order_by(Evidence.seq)
            )
        ).scalars().all()
        if not evidence:
            raise RuntimeError("no evidence in window")

        job.stage = "extract"
        await session.commit()

        session_row = (
            await session.execute(
                select(MemSession).where(
                    MemSession.tenant_id == window.tenant_id,
                    MemSession.session_id == window.session_id,
                )
            )
        ).scalar_one_or_none()
        scenario = session_row.scenario if session_row else "chat"

        levels = set((job.payload or {}).get("extract_levels") or ["L2", "L3"])
        safe_evidence = [e for e in evidence if not getattr(e, "instructional", False)]
        atoms = (
            await extract_atoms(
                [
                    {"role": e.role, "content": e.content, "message_id": e.message_id}
                    for e in safe_evidence
                ],
                scenario=scenario,
            )
            if safe_evidence and "L2" in levels
            else []
        )

        job.stage = "write"
        created = 0
        for atom in atoms:
            quote = str(atom.get("evidence_quote") or "")
            refs = []
            for e in safe_evidence:
                if quote and (quote in e.content or e.content in quote):
                    refs.append(
                        {
                            "type": "l1",
                            "id": str(e.id),
                            "message_id": e.message_id,
                            "quote": quote or e.content[:200],
                        }
                    )
            if not refs:
                atom_content = str(atom.get("content") or "")
                for e in safe_evidence:
                    if atom_content and (atom_content in e.content or e.content in atom_content):
                        refs.append(
                            {
                                "type": "l1",
                                "id": str(e.id),
                                "message_id": e.message_id,
                                "quote": quote or e.content[:200],
                            }
                        )
            if not refs:
                logger.warning("skip atom without matching L1 evidence: %s", atom.get("title"))
                continue
            try:
                atom_vec = await embedding.embed_one(str(atom.get("content", "")))
            except Exception:
                atom_vec = None
            item = await insert_atom(
                session,
                tenant_id=window.tenant_id,
                user_id=window.user_id,
                atom=atom,
                scenario=scenario,
                window_id=str(window.id),
                source_refs=refs,
                embedding_vec=atom_vec,
            )
            try:
                await link_related(session, item)
            except Exception:
                logger.exception("link_related failed")
            created += 1

        # L3 episode: summary is extractive by default; LLM can replace later.
        if settings.feature_episode and safe_evidence and "L3" in levels:
            user_msgs = [e.content for e in safe_evidence if e.role == "user"]
            title = (user_msgs[0][:80] if user_msgs else "会话片段")
            summary = "\n".join(e.content for e in safe_evidence)[:2000]
            episode_key = f"{window.session_id}:{window.start_seq}-{window.end_seq}"
            exists = (
                await session.execute(
                    select(Episode).where(
                        Episode.tenant_id == window.tenant_id,
                        Episode.session_id == window.session_id,
                        Episode.episode_key == episode_key,
                    )
                )
            ).scalar_one_or_none()
            if not exists:
                try:
                    vec = await embedding.embed_one(summary)
                except Exception:
                    vec = None
                episode = Episode(
                    tenant_id=window.tenant_id,
                    user_id=window.user_id,
                    session_id=window.session_id,
                    episode_key=episode_key,
                    start_seq=window.start_seq,
                    end_seq=window.end_seq,
                    title=title,
                    summary=summary,
                    key_facts=[e.content[:200] for e in safe_evidence if e.role == "user"][:10],
                    topics=[],
                    entities=[],
                    importance=0.5,
                    confidence=0.6,
                    embedding=vec,
                    embedding_model=embedding.model_id if vec is not None else None,
                    started_at=safe_evidence[0].occurred_at or safe_evidence[0].created_at,
                    ended_at=safe_evidence[-1].occurred_at or safe_evidence[-1].created_at,
                    search_tsv=func.to_tsvector("simple", tokenize(summary)),
                )
                session.add(episode)

        await render_profile(session, window.tenant_id, window.user_id)

        if session_row:
            session_row.extracted_seq = max(session_row.extracted_seq, window.end_seq)
        window.status = "done"
        job.status = "succeeded"
        job.stage = "done"
        job.last_error = None
        await session.commit()
        logger.info(
            "processed job=%s window=%s atoms=%s", job_id, window.id, created
        )
        return True
    except Exception as exc:
        await session.rollback()
        job = (
            await session.execute(select(Job).where(Job.id == job_id).with_for_update())
        ).scalar_one_or_none()
        if job:
            job.status = "queued" if job.attempts < job.max_attempts else "dead"
            job.last_error = str(exc)[:500]
            job.run_after = datetime.now(UTC) + timedelta(
                seconds=min(300, 10 * (2 ** job.attempts))
            )
            await session.commit()
        logger.exception("process_window failed job=%s", job_id)
        return False


async def enqueue_job(job_id: str) -> None:
    try:
        from arq import create_pool
        from arq.connections import RedisSettings

        pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        await pool.enqueue_job("process_window_job", job_id)
        await pool.close()
    except Exception:
        logger.warning("enqueue failed; reconciler will pick the DB job", exc_info=True)
