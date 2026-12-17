"""Embedding client: OpenAI-compatible HTTP or local deterministic hash fallback."""
from __future__ import annotations

import hashlib
import logging
import math
import re

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingError(RuntimeError):
    """Remote embedding failed; callers must not silently mix vector spaces."""


_TOKEN_RE = re.compile(r"[\w一-鿿]+")


def hash_embedding(text: str, dim: int | None = None) -> list[float]:
    dim = dim or settings.embedding_dim
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec
    for token in tokens:
        for n in range(1, min(3, len(token)) + 1):
            gram = token[:n]
            idx = int(hashlib.sha256(gram.encode("utf-8")).hexdigest(), 16) % dim
            vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class EmbeddingClient:
    @property
    def enabled(self) -> bool:
        return settings.embedding_enabled

    @property
    def dim(self) -> int:
        return settings.embedding_dim

    @property
    def model_id(self) -> str:
        if not self.enabled:
            return f"local-hash-{self.dim}"
        return settings.embedding_model or "unknown-embedding"

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not self.enabled:
            return [hash_embedding(text) for text in texts]
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{settings.embedding_base_url.rstrip('/')}/embeddings",
                    headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
                    json={"model": settings.embedding_model, "input": texts},
                )
                resp.raise_for_status()
                data = sorted(resp.json()["data"], key=lambda item: item.get("index", 0))
                vectors = [item["embedding"] for item in data]
        except Exception as exc:
            logger.error("remote embedding failed: %s", exc)
            raise EmbeddingError(f"embedding request failed: {exc}") from exc
        if len(vectors) != len(texts):
            raise EmbeddingError(
                f"embedding count mismatch: expected {len(texts)}, got {len(vectors)}"
            )
        for vector in vectors:
            if len(vector) != self.dim:
                raise EmbeddingError(
                    f"embedding dimension mismatch: expected {self.dim}, got {len(vector)}"
                )
        return vectors

    async def embed_one(self, text: str) -> list[float]:
        return (await self.embed([text]))[0]


embedding = EmbeddingClient()
