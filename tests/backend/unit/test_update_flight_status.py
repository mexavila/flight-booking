"""Unit tests for UpdateFlightStatus: delay rules, dual-channel broadcast (P7.2)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.update_flight_status import UpdateFlightStatus
from app.domain.errors import NotFound, ValidationError
from app.domain.flights import Flight, FlightStatus


def _flight(status: FlightStatus = FlightStatus.SCHEDULED) -> Flight:
    return Flight(
        id="f1",
        origin="BOG",
        destination="MDE",
        departure_at=datetime(2026, 1, 2, 6, 0, tzinfo=UTC),
        price=189000,
        status=status,
        seat_rows=30,
        seat_cols="ABCDEF",
    )


class FakeRepo:
    def __init__(self, existing: Flight | None) -> None:
        self._existing = existing
        self.calls: list[tuple[FlightStatus, int]] = []

    async def search(self, *_a: object) -> list[Flight]:
        return []

    async def get(self, _id: str) -> Flight | None:
        return self._existing

    async def update_status(self, _flight_id: str, status: FlightStatus) -> Flight | None:
        return None

    async def set_status_and_delay(
        self, _flight_id: str, status: FlightStatus, delay_minutes: int
    ) -> Flight | None:
        if self._existing is None:
            return None
        self.calls.append((status, delay_minutes))
        return self._existing.with_status(status, delay_minutes)


class FakeBroker:
    def __init__(self) -> None:
        self.global_events: list[tuple[str, dict[str, object]]] = []
        self.flight_events: list[tuple[str, str, dict[str, object]]] = []

    async def publish_global(self, event_type: str, payload: dict[str, object]) -> None:
        self.global_events.append((event_type, payload))

    async def publish(
        self, flight_id: str, event_type: str, payload: dict[str, object]
    ) -> dict[str, object]:
        self.flight_events.append((flight_id, event_type, payload))
        return {}


def _use_case(repo: FakeRepo, broker: FakeBroker) -> UpdateFlightStatus:
    return UpdateFlightStatus(repo, broker)  # type: ignore[arg-type]


async def test_delayed_with_minutes_publishes_dual_channel() -> None:
    repo, broker = FakeRepo(_flight()), FakeBroker()
    flight = await _use_case(repo, broker).execute("f1", FlightStatus.DELAYED, delay_minutes=45)
    assert flight.status is FlightStatus.DELAYED
    assert flight.delay_minutes == 45
    assert repo.calls == [(FlightStatus.DELAYED, 45)]
    # Global channel (public list) and per-flight channel (seat map / dashboard).
    assert broker.global_events[0][0] == "flight.updated"
    assert broker.flight_events[0][1] == "flight.updated"
    payload = broker.global_events[0][1]
    assert payload["status"] == "DELAYED"
    assert payload["delay_minutes"] == 45
    assert payload["departure_at"] == "2026-01-02T06:45:00+00:00"


async def test_delayed_without_minutes_is_validation_error() -> None:
    repo, broker = FakeRepo(_flight()), FakeBroker()
    with pytest.raises(ValidationError):
        await _use_case(repo, broker).execute("f1", FlightStatus.DELAYED, delay_minutes=0)
    assert repo.calls == []
    assert broker.global_events == []


async def test_delayed_with_negative_minutes_is_validation_error() -> None:
    with pytest.raises(ValidationError):
        await _use_case(FakeRepo(_flight()), FakeBroker()).execute(
            "f1", FlightStatus.DELAYED, delay_minutes=-5
        )


@pytest.mark.parametrize(
    "status", [FlightStatus.SCHEDULED, FlightStatus.CANCELLED, FlightStatus.SOLD_OUT]
)
async def test_non_delayed_status_forces_zero_delay(status: FlightStatus) -> None:
    repo, broker = FakeRepo(_flight(FlightStatus.DELAYED)), FakeBroker()
    flight = await _use_case(repo, broker).execute("f1", status, delay_minutes=30)
    assert flight.status is status
    assert flight.delay_minutes == 0
    assert repo.calls == [(status, 0)]
    assert broker.global_events[0][1]["delay_minutes"] == 0


async def test_missing_flight_raises_not_found_without_events() -> None:
    broker = FakeBroker()
    with pytest.raises(NotFound):
        await _use_case(FakeRepo(None), broker).execute("nope", FlightStatus.CANCELLED)
    assert broker.global_events == []
    assert broker.flight_events == []


def test_effective_departure_adds_the_delay() -> None:
    flight = _flight().with_status(FlightStatus.DELAYED, 90)
    assert flight.effective_departure_at == datetime(2026, 1, 2, 7, 30, tzinfo=UTC)
