from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.core.timeutil import parse_time_mentions


def _local_date(value: str) -> str:
    dt = datetime.fromisoformat(value)
    return dt.astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat()


def test_yesterday():
    ref = datetime(2026, 12, 15, 12, tzinfo=UTC)
    mentions = parse_time_mentions("昨天我去了杭州", ref)
    assert any(m["text"] == "昨天" for m in mentions)
    assert _local_date(mentions[0]["start"]) == "2026-12-14"


def test_next_week_saturday():
    ref = datetime(2026, 12, 15, 12, tzinfo=UTC)  # Tuesday
    mentions = parse_time_mentions("下周六搬家", ref)
    assert any(m["text"] == "下周六" for m in mentions)
    assert _local_date(mentions[0]["start"]) == "2026-12-26"


def test_last_month():
    ref = datetime(2026, 1, 10, 12, tzinfo=UTC)
    mentions = parse_time_mentions("上个月换了工作", ref)
    assert any(m["text"] == "上个月" for m in mentions)
    assert _local_date(mentions[0]["start"]) == "2025-12-01"
