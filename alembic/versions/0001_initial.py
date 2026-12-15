"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-15
"""
from alembic import op

from app.db.models import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=bind)
    for table, column, name in (
        ("mem_evidence", "search_tsv", "idx_evidence_tsv"),
        ("mem_items", "search_tsv", "idx_items_tsv"),
        ("mem_episodes", "search_tsv", "idx_episodes_tsv"),
    ):
        op.execute(
            f"CREATE INDEX IF NOT EXISTS {name} ON {table} USING gin ({column})"
        )
    for table, name in (
        ("mem_evidence", "idx_evidence_embedding"),
        ("mem_items", "idx_items_embedding"),
        ("mem_episodes", "idx_episodes_embedding"),
    ):
        op.execute(
            f"CREATE INDEX IF NOT EXISTS {name} ON {table} USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
