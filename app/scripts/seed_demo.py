"""Send a small demo conversation to the local MemCurator service."""
from __future__ import annotations

import os

import httpx

BASE_URL = os.getenv("MEMCURATOR_BASE_URL", "http://localhost:8000")
API_KEY = os.getenv("MEMCURATOR_API_KEY", "change_me")


def main() -> None:
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    payload = {
        "request_id": "seed-demo-001",
        "user_id": "demo-user",
        "session_id": "demo-session",
        "scenario": "chat",
        "messages": [
            {
                "role": "user",
                "content": "我家在青山镇，以后咖啡只喝美式，不喜欢太甜的东西。",
                "timestamp": 1704067200000,
            },
            {
                "role": "assistant",
                "content": "记住了：你家在青山镇；咖啡默认美式、不加糖。",
                "timestamp": 1704067800000,
            },
        ],
        "add_options": {"flush": True},
    }
    with httpx.Client(timeout=30) as client:
        add = client.post(f"{BASE_URL}/v1/add", headers=headers, json=payload)
        add.raise_for_status()
        print("add:", add.json())
        search = client.post(
            f"{BASE_URL}/v1/search",
            headers=headers,
            json={"query": "我家在哪个城市？", "user_id": "demo-user", "top_k": 8},
        )
        search.raise_for_status()
        print("search:", search.json())


if __name__ == "__main__":
    main()
