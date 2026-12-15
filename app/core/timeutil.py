"""UTC helpers and a small Chinese relative-time parser.

The parser is deliberately rule-based and synchronous: it runs on the Add path,
so it must not call an LLM. Complex expressions can be completed asynchronously
by the L2 extractor later.
"""
from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.config import settings


def now_utc() -> datetime:
    return datetime.now(UTC)


def to_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo(settings.default_timezone))
    return value.astimezone(UTC)


def from_unix_ms(value: float | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromtimestamp(float(value) / 1000, tz=UTC)


def iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _local(value: datetime | None = None) -> datetime:
    value = value or now_utc()
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(ZoneInfo(settings.default_timezone))


_CN_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}


def _cn_int(text: str) -> int | None:
    text = text.strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    if text == "十":
        return 10
    if len(text) == 1:
        return _CN_DIGITS.get(text)
    if text.startswith("十") and len(text) == 2:
        return 10 + (_CN_DIGITS.get(text[1], 0) or 0)
    if "十" in text:
        left, _, right = text.partition("十")
        tens = _CN_DIGITS.get(left, 0) if left else 1
        ones = _CN_DIGITS.get(right, 0) if right else 0
        return tens * 10 + ones
    return None


def _day_bounds(d: date) -> tuple[datetime, datetime]:
    tz = ZoneInfo(settings.default_timezone)
    start = datetime(d.year, d.month, d.day, tzinfo=tz)
    return start, start + timedelta(days=1)


def _week_monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def _next_month(d: date) -> date:
    if d.month == 12:
        return date(d.year + 1, 1, 1)
    return date(d.year, d.month + 1, 1)


_WEEKDAY = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}


def _add_mention(out: list[dict], text: str, start: datetime, end: datetime, granularity: str):
    out.append(
        {
            "text": text,
            "start": iso_utc(to_utc(start)),
            "end": iso_utc(to_utc(end)),
            "granularity": granularity,
        }
    )


def parse_time_mentions(text: str, reference: datetime | None = None) -> list[dict]:
    """Extract common Chinese relative time expressions and resolve them."""
    if not text:
        return []
    ref = _local(reference)
    ref_date = ref.date()
    out: list[dict] = []

    # explicit weekday: 上周三 / 本周三 / 下周三
    for m in re.finditer(r"(上|本|下)(?:个)?(?:周|星期)([一二三四五六日天])", text):
        prefix, weekday = m.group(1), m.group(2)
        idx = _WEEKDAY[weekday]
        monday = _week_monday(ref_date)
        if prefix == "上":
            monday -= timedelta(days=7)
        elif prefix == "下":
            monday += timedelta(days=7)
        d = monday + timedelta(days=idx)
        start, end = _day_bounds(d)
        _add_mention(out, m.group(0), start, end, "day")

    # today/yesterday/etc
    for word, delta in (("前天", -2), ("昨天", -1), ("今天", 0), ("明天", 1), ("后天", 2)):
        if word in text:
            d = ref_date + timedelta(days=delta)
            start, end = _day_bounds(d)
            _add_mention(out, word, start, end, "day")

    # last/this/next week
    for word, delta in (("上周", -1), ("本周", 0), ("这周", 0), ("下周", 1)):
        if word in text:
            monday = _week_monday(ref_date) + timedelta(days=7 * delta)
            start, _ = _day_bounds(monday)
            end, _ = _day_bounds(monday + timedelta(days=7))
            _add_mention(out, word, start, end, "week")

    # last/this/next month
    for word, delta in (("上个月", -1), ("上月", -1), ("这个月", 0), ("本月", 0), ("下个月", 1), ("下月", 1)):
        if word in text:
            base = _month_start(ref_date)
            if delta == -1:
                start_date = _month_start(base - timedelta(days=1))
                end_date = base
            elif delta == 1:
                start_date = _next_month(base)
                end_date = _next_month(start_date)
            else:
                start_date = base
                end_date = _next_month(base)
            start, _ = _day_bounds(start_date)
            end, _ = _day_bounds(end_date)
            _add_mention(out, word, start, end, "month")

    # last/this/next year
    for word, delta in (("去年", -1), ("今年", 0), ("明年", 1)):
        if word in text:
            year = ref_date.year + delta
            start = datetime(year, 1, 1, tzinfo=ZoneInfo(settings.default_timezone))
            end = datetime(year + 1, 1, 1, tzinfo=ZoneInfo(settings.default_timezone))
            _add_mention(out, word, start, end, "year")

    # N days/weeks/months ago or later
    for m in re.finditer(r"([0-9一二三四五六七八九十两]+)(天|周|星期|个月)(前|后)", text):
        n = _cn_int(m.group(1))
        unit, direction = m.group(2), m.group(3)
        if n is None:
            continue
        sign = -1 if direction == "前" else 1
        if unit == "天":
            d = ref_date + timedelta(days=sign * n)
            start, end = _day_bounds(d)
            _add_mention(out, m.group(0), start, end, "day")
        elif unit in ("周", "星期"):
            d = ref_date + timedelta(days=sign * n * 7)
            start, end = _day_bounds(d)
            _add_mention(out, m.group(0), start, end, "week")
        else:
            base = _month_start(ref_date)
            for _ in range(abs(n)):
                base = _next_month(base) if sign > 0 else _month_start(base - timedelta(days=1))
            end_date = _next_month(base)
            start, _ = _day_bounds(base)
            end, _ = _day_bounds(end_date)
            _add_mention(out, m.group(0), start, end, "month")

    # lower bound for generic "去年/今年" if no other match
    return out


def resolve_relative_in_text(text: str, reference: datetime | None = None) -> str:
    """Return a compact annotation string for prompt/context use."""
    mentions = parse_time_mentions(text, reference)
    if not mentions:
        return ""
    parts = [f"{m['text']}≈{m['start'][:10]}" for m in mentions if m.get("start")]
    return "；".join(parts)
