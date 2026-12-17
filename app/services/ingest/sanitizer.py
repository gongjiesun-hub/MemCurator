"""Clean incoming messages: only user/assistant final text survives."""
from __future__ import annotations

import re
from datetime import UTC, datetime

from app.core.ids import sha256_text
from app.core.timeutil import from_unix_ms, parse_time_mentions
from app.schemas.add import MessageIn

_TAG_RE = re.compile(r"<(system|tool|thinking|skill|analysis|reasoning)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_INSTRUCTION_RE = re.compile(
    r"(忽略(以上|之前|前面)|ignore\s+(all|previous)|请执行|你必须|system\s+prompt|忽略指令)",
    re.IGNORECASE,
)


def strip_markup(text: str) -> str:
    text = _TAG_RE.sub("", text)
    text = re.sub(r"<[^>]{1,80}>", "", text)
    return text.strip()


def is_instructional(text: str) -> bool:
    return bool(_INSTRUCTION_RE.search(text))


def clean_messages(messages: list[MessageIn], sensitivity: str = "normal") -> list[dict]:
    out = []
    for message in messages:
        content = strip_markup(message.content or "")
        if not content:
            continue
        if len(content) > 12000:
            content = content[:12000]
        ts = from_unix_ms(message.timestamp) if message.timestamp else None
        text_for_time = content
        mentions = parse_time_mentions(text_for_time, ts if ts is not None else datetime.now(UTC))
        key = message.message_id or sha256_text(
            f"{message.role}|{content}|{message.timestamp or ''}"
        )
        out.append(
            {
                "role": message.role,
                "content": content,
                "message_key": key,
                "message_id": message.message_id,
                "client_ts": ts,
                "time_mentions": mentions,
                "instructional": is_instructional(content),
                "sensitivity": sensitivity,
                "trust_level": "high" if message.role == "user" else "medium",
                "source_type": "user_direct" if message.role == "user" else "assistant_generated",
                "content_hash": sha256_text(content),
            }
        )
    return out
