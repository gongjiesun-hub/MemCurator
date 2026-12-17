from app.services.recall.query import rrf_fuse


def test_rrf_prefers_multi_channel_hits():
    fused = rrf_fuse(
        {
            "lex": [{"id": "a", "content": "A"}, {"id": "b", "content": "B"}],
            "sem": [{"id": "a", "content": "A"}, {"id": "c", "content": "C"}],
        }
    )
    assert fused[0]["id"] == "a"


def test_rrf_ignores_duplicate_ids_in_same_channel():
    fused = rrf_fuse(
        {
            "lex": [
                {"id": "a", "content": "A"},
                {"id": "a", "content": "A"},
                {"id": "b", "content": "B"},
            ],
            "sem": [{"id": "a", "content": "A"}],
        }
    )
    scores = {item["id"]: item["rrf"] for item in fused}
    assert abs(scores["a"] - (1 / 61 + 1 / 61)) < 1e-9
    assert abs(scores["b"] - 1 / 62) < 1e-9
