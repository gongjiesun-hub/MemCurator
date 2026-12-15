"""Minimal offline retrieval evaluation.

Input JSONL: {"user_id": "...", "query": "...", "gold_ids": ["..."]}
"""
from __future__ import annotations

import argparse
import json
import os

import httpx

BASE_URL = os.getenv("MEMCURATOR_BASE_URL", "http://localhost:8000")
API_KEY = os.getenv("MEMCURATOR_API_KEY", "change_me")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="eval/datasets/chat_sample.jsonl")
    parser.add_argument("--top-k", type=int, default=10)
    args = parser.parse_args()

    with open(args.file, encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    hits = 0
    labeled = 0
    abstained = 0
    with httpx.Client(timeout=30) as client:
        for row in rows:
            resp = client.post(
                f"{BASE_URL}/v1/search",
                headers=headers,
                json={"query": row["query"], "user_id": row["user_id"], "top_k": args.top_k},
            )
            resp.raise_for_status()
            body = resp.json()
            data = body.get("data", [])
            if body.get("meta", {}).get("abstained"):
                abstained += 1
            gold = set(row.get("gold_ids", []))
            if not gold:
                continue
            returned = {item.get("id") for item in data}
            labeled += 1
            if gold & returned:
                hits += 1
    print(
        json.dumps(
            {
                "queries": len(rows),
                "labeled_queries": labeled,
                "recall_at_k": round(hits / labeled, 4) if labeled else None,
                "abstained": abstained,
                "k": args.top_k,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
