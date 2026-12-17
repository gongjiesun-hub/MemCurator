#!/usr/bin/env python3
"""Zero-dependency MemCurator reference CLI (search / add / status)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from typing import Any

BASE_URL = os.getenv("MEMCURATOR_BASE_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.getenv("MEMCURATOR_API_KEY", "change_me")


def request(method: str, path: str, body: Any = None) -> Any:
    url = f"{BASE_URL}{path}"
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {API_KEY}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = resp.read().decode("utf-8")
            return json.loads(payload) if payload else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"request failed: {exc.reason}") from exc


def cmd_search(args: argparse.Namespace) -> Any:
    body: dict[str, Any] = {
        "query": args.query,
        "user_id": args.user_id,
        "top_k": args.top_k,
        "scenario": args.scenario,
        "recall_options": {
            "multi_hop": args.multi_hop,
            "abstain_policy": args.abstain_policy,
        },
    }
    if args.session_id:
        body["session_id"] = args.session_id
    if args.budget_tokens is not None:
        body["recall_options"]["budget_tokens"] = args.budget_tokens
    return request("POST", "/v1/search", body)


def _parse_messages(items: list[str]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for raw in items:
        role, sep, content = raw.partition(":")
        if not sep:
            role, content = "user", raw
        role = role.strip().lower()
        if role not in ("user", "assistant"):
            raise SystemExit(f"unsupported role: {role}")
        messages.append({"role": role, "content": content.strip()})
    return messages


def cmd_add(args: argparse.Namespace) -> Any:
    messages = _parse_messages(args.message)
    if not messages:
        raise SystemExit("at least one --message is required")
    body = {
        "request_id": args.request_id or f"req-{uuid.uuid4()}",
        "user_id": args.user_id,
        "session_id": args.session_id,
        "scenario": args.scenario,
        "messages": messages,
        "add_options": {"flush": args.flush, "sensitivity": args.sensitivity},
    }
    return request("POST", "/v1/add", body)


def cmd_status(_args: argparse.Namespace) -> Any:
    try:
        return request("GET", "/readyz")
    except SystemExit:
        return request("GET", "/healthz")


def main() -> None:
    parser = argparse.ArgumentParser(description="MemCurator reference CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    search = sub.add_parser("search", help="POST /v1/search")
    search.add_argument("--query", required=True)
    search.add_argument("--user-id", required=True)
    search.add_argument("--session-id")
    search.add_argument("--scenario", default="chat")
    search.add_argument("--top-k", type=int, default=8)
    search.add_argument("--multi-hop", choices=["auto", "on", "off"], default="auto")
    search.add_argument("--abstain-policy", choices=["soft", "strict"], default="soft")
    search.add_argument("--budget-tokens", type=int)
    search.set_defaults(func=cmd_search)

    add = sub.add_parser("add", help="POST /v1/add")
    add.add_argument("--user-id", required=True)
    add.add_argument("--session-id", required=True)
    add.add_argument("--scenario", default="chat")
    add.add_argument("--request-id")
    add.add_argument("--message", action="append", default=[], help="ROLE:CONTENT (default role=user)")
    add.add_argument("--flush", action=argparse.BooleanOptionalAction, default=True)
    add.add_argument("--sensitivity", choices=["normal", "private", "secret"], default="normal")
    add.set_defaults(func=cmd_add)

    status = sub.add_parser("status", help="GET /readyz (fallback /healthz)")
    status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    result = args.func(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
