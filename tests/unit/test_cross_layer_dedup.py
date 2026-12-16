from app.services.recall.cross_layer_dedup import dedup_candidates


def _l1(eid, content, score=0.8):
    return {"id": eid, "kind": "evidence", "level": 1, "content": content, "final_score": score}


def _item(mid, content, refs, score=0.9):
    return {
        "id": mid,
        "kind": "item",
        "level": 2,
        "content": content,
        "source_refs": [{"type": "l1", "id": ref} for ref in refs],
        "final_score": score,
    }


def test_same_fact_l1_l2_keeps_l1():
    out = dedup_candidates(
        [
            _l1("e1", "以后咖啡只喝美式", 0.7),
            _item("m1", "以后咖啡只喝美式", ["e1"], 0.9),
        ]
    )
    assert [c["id"] for c in out] == ["e1"]
    assert out[0]["dedup_merged_ids"] == ["m1"]


def test_same_source_different_facts_stay():
    out = dedup_candidates(
        [
            _l1("e1", "我家在青山镇，以后咖啡只喝美式", 0.7),
            _item("m1", "以后咖啡只喝美式", ["e1"], 0.9),
            _item("m2", "我家在青山镇", ["e1"], 0.85),
        ]
    )
    ids = {c["id"] for c in out}
    assert ids == {"e1", "m1", "m2"}


def test_l3_multi_evidence_summary_not_merged():
    episode = {
        "id": "ep1",
        "kind": "episode",
        "level": 3,
        "content": "用户：以后咖啡只喝美式。助手：记住了。",
        "final_score": 0.8,
    }
    out = dedup_candidates(
        [_l1("e1", "以后咖啡只喝美式", 0.9), episode],
        episode_sources={"ep1": {"e1", "e2"}},
    )
    assert {c["id"] for c in out} == {"e1", "ep1"}
