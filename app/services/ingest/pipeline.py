from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import QuotaExceededError, RequestConflictError
from app.core.ids import sha256_text
from app.db.models import (
    AuditLog,
    Evidence,
    Feedback,
    Job,
    RawEvent,
    Window,
)
from app.db.models import Session as MemSession
from app.schemas.add import AddMeta, AddRequest, AddResponse
from app.services.embedding.client import embedding
from app.services.governance.feedback import apply_feedback
from app.services.governance.quota import enforce_and_record
from app.services.ingest.indexer import tsvector
from app.services.ingest.processor import enqueue_job, process_window
from app.services.ingest.sanitizer import clean_messages

logger = logging.getLogger(__name__)


async def add_messages(
    session: AsyncSession, req: AddRequest, tenant_id: str
) -> AddResponse:
    async with session.begin():
        cleaned = clean_messages(req.messages, req.add_options.sensitivity)
        if not cleaned and not req.feedback:
            raise ValueError("no valid user/assistant message after cleaning")

        content_hash = sha256_text(
            "|".join(m["content_hash"] for m in cleaned) or req.request_id
        )
        store_raw = (
            req.add_options.store_raw
            if req.add_options.store_raw is not None
            else settings.ingest_store_raw
        )
        payload = (
            req.model_dump(mode="json")
            if store_raw
            else {"request_id": req.request_id, "store_raw": False}
        )
        raw_id = (
            await session.execute(
                pg_insert(RawEvent)
                .values(
                    tenant_id=tenant_id,
                    request_id=req.request_id,
                    user_id=req.user_id,
                    agent_id=req.agent_id,
                    session_id=req.session_id,
                    payload=payload,
                    content_hash=content_hash,
                )
                .on_conflict_do_nothing(index_elements=["tenant_id", "request_id"])
                .returning(RawEvent.id)
            )
        ).scalar_one_or_none()
        if raw_id is None:
            existing = (
                await session.execute(
                    select(RawEvent).where(
                        RawEvent.tenant_id == tenant_id,
                        RawEvent.request_id == req.request_id,
                    )
                )
            ).scalar_one_or_none()
            if existing and existing.content_hash != content_hash:
                raise RequestConflictError("request_id already used with different content")
            return AddResponse(
                success=True,
                request_id=req.request_id,
                user_id=req.user_id,
                session_id=req.session_id,
                meta=AddMeta(idempotent_replay=True),
            )

        await enforce_and_record(
            session,
            tenant_id,
            req.user_id,
            ingest_calls=1,
            llm_tokens=sum(len(m["content"]) // 2 for m in cleaned),
        )

        session_row = (
            await session.execute(
                select(MemSession)
                .where(
                    MemSession.tenant_id == tenant_id,
                    MemSession.session_id == req.session_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not session_row:
            inserted_id = (
                await session.execute(
                    pg_insert(MemSession)
                    .values(
                        tenant_id=tenant_id,
                        session_id=req.session_id,
                        user_id=req.user_id,
                        agent_id=req.agent_id,
                        scenario=req.scenario,
                    )
                    .on_conflict_do_nothing(index_elements=["tenant_id", "session_id"])
                    .returning(MemSession.id)
                )
            ).scalar_one_or_none()
            if inserted_id is not None:
                session_row = (
                    await session.execute(
                        select(MemSession)
                        .where(MemSession.id == inserted_id)
                        .with_for_update()
                    )
                ).scalar_one()
            else:
                session_row = (
                    await session.execute(
                        select(MemSession)
                        .where(
                            MemSession.tenant_id == tenant_id,
                            MemSession.session_id == req.session_id,
                        )
                        .with_for_update()
                    )
                ).scalar_one()
        if session_row.user_id != req.user_id:
            raise ValueError("session_id belongs to another user")

        duplicates = 0
        added_tokens = 0
        seq = session_row.last_seq
        for msg in cleaned:
            exists = (
                await session.execute(
                    select(Evidence.id).where(
                        Evidence.tenant_id == tenant_id,
                        Evidence.user_id == req.user_id,
                        Evidence.session_id == req.session_id,
                        Evidence.message_key == msg["message_key"],
                    )
                )
            ).scalar_one_or_none()
            if exists:
                duplicates += 1
                continue
            seq += 1
            try:
                vec = await embedding.embed_one(msg["content"])
                status = "ready"
                model_id = embedding.model_id
            except Exception:
                vec = None
                status = "failed"
                model_id = None
            ev = Evidence(
                tenant_id=tenant_id,
                session_id=req.session_id,
                user_id=req.user_id,
                seq=seq,
                message_key=msg["message_key"],
                message_id=msg["message_id"],
                role=msg["role"],
                content=msg["content"],
                content_hash=msg["content_hash"],
                client_ts=msg["client_ts"],
                occurred_at=msg["client_ts"],
                source_type=msg["source_type"],
                trust_level=msg["trust_level"],
                sensitivity=msg["sensitivity"],
                instructional=msg["instructional"],
                time_mentions=msg["time_mentions"],
                search_tsv=tsvector(msg["content"]),
                embedding=vec,
                embedding_model=model_id,
                embedding_status=status,
            )
            session.add(ev)
            added_tokens += len(msg["content"])

        session_row.last_seq = seq
        session_row.last_activity_at = datetime.now(UTC)

        window = None
        job = None
        should_flush = (
            req.add_options.flush
            or (seq - session_row.extracted_seq) >= settings.ingest_max_messages
            or added_tokens >= settings.ingest_max_tokens
        )
        if should_flush and seq > session_row.extracted_seq:
            if settings.queue_max_depth > 0:
                queued = (
                    await session.execute(
                        select(func.count(Job.id)).where(Job.status == "queued")
                    )
                ).scalar_one()
                if int(queued or 0) >= settings.queue_max_depth:
                    raise QuotaExceededError("extraction queue is full")
            extract_levels = req.add_options.extract_levels or ["L2", "L3"]
            start = session_row.extracted_seq + 1
            existing_window = (
                await session.execute(
                    select(Window)
                    .where(
                        Window.tenant_id == tenant_id,
                        Window.session_id == req.session_id,
                        Window.start_seq == start,
                        Window.status.in_(("pending", "failed")),
                    )
                    .order_by(Window.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if existing_window:
                window = existing_window
                window.end_seq = max(window.end_seq, seq)
                job = (
                    await session.execute(
                        select(Job).where(
                            Job.tenant_id == tenant_id, Job.window_id == window.id
                        )
                    )
                ).scalar_one_or_none()
                if job is None:
                    job = Job(
                        tenant_id=tenant_id,
                        user_id=req.user_id,
                        type="extract_window",
                        job_key=f"window:{window.id}",
                        window_id=window.id,
                        payload={"scenario": req.scenario, "extract_levels": extract_levels},
                    )
                    session.add(job)
                elif job.status == "dead":
                    job.status = "queued"
                    job.attempts = 0
                    job.last_error = None
                    job.payload = {"scenario": req.scenario, "extract_levels": extract_levels}
                await session.flush()
            else:
                window = Window(
                    tenant_id=tenant_id,
                    session_id=req.session_id,
                    user_id=req.user_id,
                    start_seq=start,
                    end_seq=seq,
                )
                session.add(window)
                await session.flush()
                job = Job(
                    tenant_id=tenant_id,
                    user_id=req.user_id,
                    type="extract_window",
                    job_key=f"window:{window.id}",
                    window_id=window.id,
                    payload={"scenario": req.scenario, "extract_levels": extract_levels},
                )
                session.add(job)
                await session.flush()
            session_row.flush_seq = seq

        for fb in req.feedback:
            recall_uuid = None
            if fb.recall_id:
                try:
                    recall_uuid = uuid.UUID(fb.recall_id)
                except ValueError:
                    recall_uuid = None
            session.add(
                Feedback(
                    tenant_id=tenant_id,
                    user_id=req.user_id,
                    recall_id=recall_uuid,
                    memory_ids=fb.memory_ids,
                    signal=fb.signal,
                    score=fb.score,
                    corrected_content=fb.corrected_content,
                    comment=fb.comment,
                )
            )
            await apply_feedback(
                session,
                tenant_id,
                req.user_id,
                memory_ids=fb.memory_ids,
                signal=fb.signal,
                corrected_content=fb.corrected_content,
            )

        session.add(
            AuditLog(
                tenant_id=tenant_id,
                actor_type="api",
                actor_id=req.user_id,
                action="add",
                object_type="raw_event",
                object_id=raw_id,
                after={
                    "request_id": req.request_id,
                    "messages": len(cleaned),
                    "flush": bool(window is not None),
                },
            )
        )

    if job:
        if settings.inline_extract:
            await process_window(session, str(job.id))
        else:
            await enqueue_job(str(job.id))

    return AddResponse(
        success=True,
        request_id=req.request_id,
        user_id=req.user_id,
        session_id=req.session_id,
        meta=AddMeta(
            job_id=str(job.id) if job else None,
            window_id=str(window.id) if window else None,
            buffered=job is None,
            duplicates=duplicates,
            indexed="fts+vector",
        ),
    )
