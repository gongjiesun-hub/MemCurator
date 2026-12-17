import uuid
from datetime import date

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import declarative_base

from app.core.config import settings

Base = declarative_base()

VECTOR_DIM = settings.embedding_dim


class RawEvent(Base):
    __tablename__ = "mem_raw_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    request_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    agent_id = Column(String)
    session_id = Column(String)
    payload = Column(JSONB, nullable=False)
    content_hash = Column(String, nullable=False)
    received_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "request_id", name="uq_raw_request"),)


class Session(Base):
    __tablename__ = "mem_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    session_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    agent_id = Column(String)
    scenario = Column(String, nullable=False, default="chat")
    last_seq = Column(BigInteger, nullable=False, default=0)
    extracted_seq = Column(BigInteger, nullable=False, default=0)
    flush_seq = Column(BigInteger, nullable=False, default=0)
    last_activity_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    status = Column(String, nullable=False, default="open")
    lock_version = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "session_id", name="uq_session"),)


class Evidence(Base):
    __tablename__ = "mem_evidence"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    session_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    seq = Column(BigInteger, nullable=False)
    message_key = Column(String, nullable=False)
    message_id = Column(String)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    content_hash = Column(String, nullable=False)
    client_ts = Column(DateTime(timezone=True))
    occurred_at = Column(DateTime(timezone=True))
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    source_type = Column(String, nullable=False, default="user_direct")
    trust_level = Column(String, nullable=False, default="high")
    sensitivity = Column(String, nullable=False, default="normal")
    instructional = Column(Boolean, nullable=False, default=False)
    time_mentions = Column(JSONB, nullable=False, default=list)
    search_tsv = Column(TSVECTOR)
    embedding = Column(Vector(VECTOR_DIM))
    embedding_model = Column(String)
    embedding_status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "session_id", "seq", name="uq_evidence_seq"),
        UniqueConstraint("tenant_id", "session_id", "message_key", name="uq_evidence_msg"),
        Index("idx_evidence_user_time", "tenant_id", "user_id", "occurred_at"),
    )


class Window(Base):
    __tablename__ = "mem_windows"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    session_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    start_seq = Column(BigInteger, nullable=False)
    end_seq = Column(BigInteger, nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "session_id", "start_seq", "end_seq", name="uq_window"),
    )


class Job(Base):
    __tablename__ = "mem_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    user_id = Column(String)
    type = Column(String, nullable=False)
    status = Column(String, nullable=False, default="queued")
    job_key = Column(String, nullable=False)
    window_id = Column(UUID(as_uuid=True), ForeignKey("mem_windows.id"))
    priority = Column(Integer, nullable=False, default=0)
    payload = Column(JSONB, nullable=False, default=dict)
    stage = Column(String)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=5)
    lease_expires_at = Column(DateTime(timezone=True))
    heartbeat_at = Column(DateTime(timezone=True))
    run_after = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_error = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "job_key", name="uq_job_key"),
        Index("idx_jobs_queue", "status", "run_after", "priority"),
    )


class Item(Base):
    __tablename__ = "mem_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    agent_id = Column(String)
    scope = Column(String, nullable=False, default="user")
    visibility = Column(String, nullable=False, default="shared")
    level = Column(SmallInteger, nullable=False, default=2)
    kind = Column(String, nullable=False)
    scenario = Column(String)
    title = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    structured = Column(JSONB, nullable=False, default=dict)
    key_facts = Column(JSONB, nullable=False, default=list)
    fact_key = Column(String)
    cardinality = Column(String, nullable=False, default="multi")
    conflict_group_id = Column(UUID(as_uuid=True))
    canonical_id = Column(UUID(as_uuid=True), ForeignKey("mem_items.id"))
    embedding = Column(Vector(VECTOR_DIM))
    embedding_model = Column(String)
    embedding_version = Column(String)
    search_tsv = Column(TSVECTOR)
    tags = Column(ARRAY(String), nullable=False, default=list)
    entities = Column(JSONB, nullable=False, default=list)
    source_type = Column(String, nullable=False, default="user_direct")
    trust_level = Column(String, nullable=False, default="high")
    sensitivity = Column(String, nullable=False, default="normal")
    importance = Column(Float, nullable=False, default=0.5)
    confidence = Column(Float, nullable=False, default=0.7)
    stability = Column(Float, nullable=False, default=1.0)
    decay_score = Column(Float, nullable=False, default=1.0)
    status = Column(String, nullable=False, default="active")
    pinned = Column(Boolean, nullable=False, default=False)
    valid_from = Column(DateTime(timezone=True))
    valid_to = Column(DateTime(timezone=True))
    event_start = Column(DateTime(timezone=True))
    event_end = Column(DateTime(timezone=True))
    observed_at = Column(DateTime(timezone=True))
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    superseded_at = Column(DateTime(timezone=True))
    expires_at = Column(DateTime(timezone=True))
    supersedes_id = Column(UUID(as_uuid=True), ForeignKey("mem_items.id"))
    superseded_by_id = Column(UUID(as_uuid=True), ForeignKey("mem_items.id"))
    source_refs = Column(JSONB, nullable=False, default=list)
    content_hash = Column(String, nullable=False)
    dedup_key = Column(String)
    access_count = Column(Integer, nullable=False, default=0)
    last_accessed_at = Column(DateTime(timezone=True))
    last_reinforced_at = Column(DateTime(timezone=True))
    reinforcement_count = Column(Integer, nullable=False, default=0)
    extractor_version = Column(String)
    prompt_version = Column(String)
    scenario_version = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("idx_items_user_level", "tenant_id", "user_id", "level", "status"),
        Index("idx_items_fact", "tenant_id", "user_id", "fact_key"),
        Index(
            "uq_items_single_active",
            "tenant_id",
            "user_id",
            "fact_key",
            unique=True,
            postgresql_where=text(
                "status = 'active' AND cardinality = 'single' AND scope = 'user' AND fact_key IS NOT NULL"
            ),
        ),
    )


class Episode(Base):
    __tablename__ = "mem_episodes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    session_id = Column(String, nullable=False)
    task_id = Column(String)
    episode_key = Column(String, nullable=False)
    start_seq = Column(BigInteger, nullable=False)
    end_seq = Column(BigInteger, nullable=False)
    title = Column(String, nullable=False)
    summary = Column(Text, nullable=False)
    key_facts = Column(JSONB, nullable=False, default=list)
    topics = Column(ARRAY(String), nullable=False, default=list)
    entities = Column(JSONB, nullable=False, default=list)
    source_type = Column(String, nullable=False, default="system_derived")
    trust_level = Column(String, nullable=False, default="high")
    importance = Column(Float, nullable=False, default=0.5)
    confidence = Column(Float, nullable=False, default=0.7)
    embedding = Column(Vector(VECTOR_DIM))
    embedding_model = Column(String)
    search_tsv = Column(TSVECTOR)
    started_at = Column(DateTime(timezone=True))
    ended_at = Column(DateTime(timezone=True))
    status = Column(String, nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "session_id", "episode_key", name="uq_episode_key"),
        Index("idx_episodes_user", "tenant_id", "user_id", "status"),
    )


class Profile(Base):
    __tablename__ = "mem_profiles"

    tenant_id = Column(String, primary_key=True)
    user_id = Column(String, primary_key=True)
    version = Column(Integer, nullable=False, default=1)
    content = Column(Text, nullable=False, default="")
    sections = Column(JSONB, nullable=False, default=dict)
    trait_ids = Column(JSONB, nullable=False, default=list)
    rendered_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Edge(Base):
    __tablename__ = "mem_edges"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    src_type = Column(String, nullable=False)
    src_id = Column(UUID(as_uuid=True), nullable=False)
    dst_type = Column(String, nullable=False)
    dst_id = Column(UUID(as_uuid=True), nullable=False)
    type = Column(String, nullable=False)
    confidence = Column(Float, nullable=False, default=0.7)
    weight = Column(Float, nullable=False, default=1.0)
    valid_from = Column(DateTime(timezone=True))
    valid_to = Column(DateTime(timezone=True))
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expired_at = Column(DateTime(timezone=True))
    meta = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "src_type", "src_id", "dst_type", "dst_id", "type", name="uq_edge"
        ),
    )


class RecallLog(Base):
    __tablename__ = "mem_recall_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    agent_id = Column(String)
    session_id = Column(String)
    scenario = Column(String)
    intent = Column(String)
    mode = Column(String)
    query = Column(Text, nullable=False)
    rewritten_query = Column(Text)
    valid_at = Column(DateTime(timezone=True))
    known_at = Column(DateTime(timezone=True))
    returned_ids = Column(JSONB, nullable=False, default=list)
    score_components = Column(JSONB, nullable=False, default=dict)
    abstained = Column(Boolean, nullable=False, default=False)
    strategy_version = Column(String)
    candidates = Column(Integer)
    latency_ms = Column(Integer)
    tokens_used = Column(Integer)
    cache_hit = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Feedback(Base):
    __tablename__ = "mem_feedback"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    recall_id = Column(UUID(as_uuid=True), ForeignKey("mem_recall_logs.id"))
    memory_ids = Column(JSONB, nullable=False, default=list)
    signal = Column(String, nullable=False)
    score = Column(Float)
    corrected_content = Column(Text)
    comment = Column(Text)
    source = Column(String, nullable=False, default="user")
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    applied_at = Column(DateTime(timezone=True))


class UsageQuota(Base):
    __tablename__ = "mem_usage_quotas"

    tenant_id = Column(String, primary_key=True)
    user_id = Column(String, primary_key=True)
    day = Column(Date, primary_key=True, default=date.today)
    ingest_calls = Column(Integer, nullable=False, default=0)
    recall_calls = Column(Integer, nullable=False, default=0)
    llm_tokens = Column(Integer, nullable=False, default=0)


class AuditLog(Base):
    __tablename__ = "mem_audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    actor_type = Column(String, nullable=False)
    actor_id = Column(String)
    action = Column(String, nullable=False)
    object_type = Column(String)
    object_id = Column(UUID(as_uuid=True))
    before = Column(JSONB)
    after = Column(JSONB)
    reason = Column(Text)
    trace_id = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class DeletionRequest(Base):
    __tablename__ = "mem_deletion_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    target_type = Column(String, nullable=False)
    target_id = Column(UUID(as_uuid=True))
    scope = Column(String, nullable=False, default="user")
    status = Column(String, nullable=False, default="pending")
    plan = Column(JSONB)
    requested_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True))
