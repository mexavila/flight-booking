from datetime import UTC, date, datetime

import pytest

from app.domain.time import BOGOTA, bogota_day_range, bogota_today, to_bogota


def test_bogota_today_uses_local_calendar_date_at_20_hours() -> None:
    now = datetime(2026, 12, 13, 1, 0, tzinfo=UTC)

    assert bogota_today(now) == date(2026, 12, 12)


def test_bogota_day_range_converts_local_midnights_to_utc() -> None:
    start, end = bogota_day_range(date(2026, 12, 12))

    assert start == datetime(2026, 12, 12, 5, 0, tzinfo=UTC)
    assert end == datetime(2026, 12, 13, 5, 0, tzinfo=UTC)


def test_to_bogota_maps_2330_to_0430_next_utc_day() -> None:
    local = datetime(2026, 12, 12, 23, 30, tzinfo=BOGOTA)

    assert local == to_bogota(datetime(2026, 12, 13, 4, 30, tzinfo=UTC))
    assert local.hour == 23
    assert local.date() == date(2026, 12, 12)


def test_to_bogota_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        to_bogota(datetime(2026, 12, 12, 23, 30))
