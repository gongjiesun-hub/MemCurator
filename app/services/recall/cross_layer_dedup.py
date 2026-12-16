"""Cross-layer recall deduplication.

L2 items carry L1 evidence references in ``source_refs``; L3 episodes map to
L1 evidence through their session/seq range. When candidates share an L1 source
and their text is effectively the same fact, keep the L1 evidence as the
canonical representation and drop the derived duplicate.
"""
from __future__ import annotations

import re
from typing import Any


def normalize_content(text: Any) -> str:
    return " ".join(str(text or "").split()).strip().lower()


def _bigrams(text: str) -> set[str]:
    compact = re.sub(r"\s+", "", text)
    if len(compact) < 2:
        return {compact} if compact else set()
    return {compact[i : i + 2] for i in range(len(compact) - 1)}


def _is_l1(candidate: dict[str, Any]) -> bool:
    return candidate.get("kind") == "evidence" or int(candidate.get("level") or 1) == 1


def _candidate_source_ids(candidate: dict[str, Any], episode_sources: dict[str, set[str]]) -> set[str]:
    if _is_l1(candidate):
        cid = candidate.get("id")
        return {str(cid)} if cid is not None else set()
    ids: set[str] = set()
    if candidate.get("kind") == "episode":
        cid = str(candidate.get("id"))
        ids.update(episode_sources.get(cid, set()))
    for ref in candidate.get("source_refs") or []:
        if not isinstance(ref, dict):
            continue
        ref_type = str(ref.get("type") or "l1").lower()
        ref_id = ref.get("id")
        if ref_type == "l1" and ref_id:
            ids.add(str(ref_id))
    return ids


def _is_duplicate_pair(
    a: dict[str, Any],
    b: dict[str, Any],
    similarity: float,
) -> bool:
    na, nb = a["_norm_content"], b["_norm_content"]
    if na == nb:
        return True
    if not (a["_source_ids"] & b["_source_ids"]):
        return False

    # Keep an L3 summary that covers multiple evidence messages; only collapse
    # an episode when it derives from a single L1 and is essentially identical.
    ep = a if a.get("kind") == "episode" else b if b.get("kind") == "episode" else None
    if ep is not None and len(ep["_source_ids"]) != 1:
        return False

    if min(len(na), len(nb)) < 4:
        return False
    sa, sb = _bigrams(na), _bigrams(nb)
    if not sa or not sb:
        return False
    union = len(sa | sb)
    if union == 0:
        return False
    return len(sa & sb) / union >= similarity


def dedup_candidates(
    candidates: list[dict[str, Any]],
    episode_sources: dict[str, set[str]] | None = None,
    similarity: float = 0.85,
) -> list[dict[str, Any]]:
    """Group same-fact candidates across layers and prefer L1 evidence."""
    episode_sources = episode_sources or {}
    prepared: list[dict[str, Any]] = []
    for candidate in candidates:
        norm = normalize_content(candidate.get("content"))
        if not norm:
            continue
        item = dict(candidate)
        item["_norm_content"] = norm
        item["_source_ids"] = _candidate_source_ids(candidate, episode_sources)
        prepared.append(item)

    groups: list[list[dict[str, Any]]] = []
    for cand in prepared:
        matched = None
        for group in groups:
            if any(_is_duplicate_pair(cand, other, similarity) for other in group):
                matched = group
                break
        if matched is not None:
            matched.append(cand)
        else:
            groups.append([cand])

    result: list[dict[str, Any]] = []
    for group in groups:
        l1 = [c for c in group if _is_l1(c)]
        pool = l1 or group
        rep = max(
            pool,
            key=lambda c: float(c.get("final_score") or c.get("rrf") or c.get("score") or 0.0),
        )
        merged_ids = [str(c.get("id")) for c in group if c is not rep]
        if merged_ids:
            rep["dedup_merged_ids"] = merged_ids
        for item in group:
            item.pop("_norm_content", None)
            item.pop("_source_ids", None)
        result.append(rep)
    return result
