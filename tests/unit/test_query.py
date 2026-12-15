from app.services.recall.query import rrf_fuse


def test_rrf_prefers_multi_channel_hits():
    fused = rrf_fuse(
        {
            "lex": [{"id": "a", "content": "A"}, {"id": "b", "content": "B"}],
            "sem": [{"id": "a", "content": "A"}, {"id": "c", "content": "C"}],
        }
    )
    assert fused[0]["id"] == "a"
