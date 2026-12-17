"""add embedding_model to episodes

Revision ID: 0002_embedding_model
Revises: 0001_initial
Create Date: 2026-12-17
"""
import sqlalchemy as sa
from alembic import op

revision = "0002_embedding_model"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("mem_episodes", sa.Column("embedding_model", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("mem_episodes", "embedding_model")
