"""Tokenization and indexing helpers for PostgreSQL FTS + pgvector."""
from __future__ import annotations

import jieba
from sqlalchemy import func

from app.services.embedding.client import embedding


def tokenize(text: str) -> str:
    return " ".join(t for t in jieba.cut_for_search(text) if t.strip())


def tsvector(text: str):
    return func.to_tsvector("simple", tokenize(text))


async def embed_text(text: str) -> tuple[list[float] | None, str]:
    try:
        return await embedding.embed_one(text), "ready"
    except Exception:
        return None, "failed"
