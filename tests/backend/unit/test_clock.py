from datetime import UTC, datetime

from app.infrastructure.clock import SystemClock


def test_system_clock_returns_aware_utc_datetime() -> None:
    now = SystemClock().now()

    assert now.tzinfo is UTC
    assert now.utcoffset().total_seconds() == 0


def test_fake_clock_can_be_advanced(fake_clock) -> None:
    expected = datetime(2026, 12, 13, 1, 0, tzinfo=UTC)

    fake_clock.set(expected)

    assert fake_clock.now() == expected

