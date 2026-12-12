from __future__ import annotations

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

TEHRAN = ZoneInfo("Asia/Tehran")


def to_tehran_iso(value: datetime | int | float | str | None) -> str | None:
    """Normalize a timestamp to ISO 8601 with the Asia/Tehran offset.

    Returns None when the value cannot be parsed. Never invents a date.
    """
    if value is None or value == "":
        return None
    dt: datetime | None = None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        if ts <= 0:
            return None
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.isdigit():
            return to_tehran_iso(int(text))
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TEHRAN).isoformat(timespec="seconds")


def parse_date_param(value: str) -> date | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def day_bounds_tehran(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=TEHRAN)
    end = datetime.combine(day, time.max, tzinfo=TEHRAN)
    return start, end
