"""Business-time helpers for flight schedules."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

BOGOTA = ZoneInfo("America/Bogota")


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(UTC)


def to_bogota(value: datetime) -> datetime:
    return _as_utc(value).astimezone(BOGOTA)


def bogota_today(now: datetime) -> date:
    return to_bogota(now).date()


def bogota_day_range(day: date) -> tuple[datetime, datetime]:
    start_local = datetime.combine(day, time.min, tzinfo=BOGOTA)
    end_local = start_local + timedelta(days=1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)
