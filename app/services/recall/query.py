from __future__ import annotations

from collections import defaultdict

import jieba


def tokenize(text: str) -> str:
    return " ".join(t for t in jieba.cut_for_search(text) if t.strip())


def rrf_fuse(channels: dict[str, list[dict]], k: int = 60) -> list[dict]:
    scores: dict[str, float] = defaultdict(float)
    merged: dict[str, dict] = {}
    for channel, items in channels.items():
        seen: set[str] = set()
        rank = 0
        for item in items:
            key = str(item["id"])
            if key in seen:
                continue
            seen.add(key)
            scores[key] += 1.0 / (k + rank + 1)
            if key not in merged:
                merged[key] = dict(item)
                merged[key]["channels"] = [channel]
                merged[key]["ranks"] = {channel: rank + 1}
            else:
                merged[key]["channels"].append(channel)
                merged[key]["ranks"][channel] = rank + 1
            rank += 1
    for key, item in merged.items():
        item["rrf"] = scores[key]
    return sorted(merged.values(), key=lambda x: x["rrf"], reverse=True)


def approx_tokens(text: str) -> int:
    if not text:
        return 0
    # Conservative approximation for mixed Chinese/English; real deployments
    # should swap in the target model tokenizer.
    return max(1, len(text) // 2)
