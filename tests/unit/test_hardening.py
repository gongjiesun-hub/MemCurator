from datetime import UTC, datetime

import pytest

from app.api.deps import _configured_keys
from app.core.config import settings
from app.schemas.search import SearchRequest
from app.services.embedding import client as embedding_module
from app.services.embedding.client import EmbeddingClient, EmbeddingError
from app.services.recall.pipeline import _candidate_matches, _parse_dt, _parse_time_range


def test_multi_tenant_key_mapping(monkeypatch):
    monkeypatch.setattr(settings, "memcurator_api_keys", "k1:t1,k2:t2")
    assert _configured_keys() == [("k1", "t1"), ("k2", "t2")]
    monkeypatch.setattr(settings, "memcurator_api_keys", '{"k3":"t3"}')
    assert _configured_keys() == [("k3", "t3")]


def test_parse_time_range_and_filters():
    start, end = _parse_time_range({"from": "2026-01-01T00:00:00Z", "to": "2026-02-01"})
    assert start == datetime(2026, 1, 1, tzinfo=UTC)
    assert end == datetime(2026, 2, 1, tzinfo=UTC)
    with pytest.raises(ValueError):
        _parse_dt("not-a-date", "valid_at")
    with pytest.raises(ValueError):
        _parse_time_range({"start": "2026-02-01", "end": "2026-01-01"})

    req = SearchRequest(
        query="q",
        user_id="u",
        filters={"levels": [2], "tags": ["work"], "entities": ["青山镇"]},
    )
    assert _candidate_matches(
        {"level": 2, "tags": ["work"], "entities": ["青山镇"], "content": "..."}, req
    )
    assert not _candidate_matches(
        {"level": 2, "tags": ["chat"], "entities": ["青山镇"], "content": "..."}, req
    )


@pytest.mark.asyncio
async def test_remote_embedding_failure_raises(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "openai_compatible")
    monkeypatch.setattr(settings, "embedding_base_url", "http://embed.local")
    monkeypatch.setattr(settings, "embedding_api_key", "k")
    monkeypatch.setattr(settings, "embedding_model", "bge-m3")

    class Boom:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            raise RuntimeError("network down")

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(embedding_module.httpx, "AsyncClient", Boom)
    client = EmbeddingClient()
    assert client.model_id == "bge-m3"
    with pytest.raises(EmbeddingError):
        await client.embed(["hello"])
