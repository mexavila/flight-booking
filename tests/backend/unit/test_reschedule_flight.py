from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.application.reschedule_flight import RescheduleFlight
from app.domain.errors import NotFound, ValidationError
from app.domain.flights import Flight


class FakeClock:
    def now(self) -> datetime:
        return datetime(2026, 12, 12, 12, 0, tzinfo=UTC)


class FakeRepository:
    def __init__(self) -> None:
        self.calls: list[tuple[str, datetime]] = []

    async def reschedule(self, flight_id: str, departure_at: datetime) -> Flight | None:
        self.calls.append((flight_id, departure_at))
        return None


class FakeBroker:
    async def publish_global(self, _event_type: str, _payload: dict[str, object]) -> None:
        return None

    async def publish(
        self, _flight_id: str, _event_type: str, _payload: dict[str, object]
    ) -> dict[str, object]:
        return {}


def use_case(repository: FakeRepository) -> RescheduleFlight:
    return RescheduleFlight(repository, FakeBroker(), FakeClock())  # type: ignore[arg-type]


@pytest.mark.parametrize("minutes", [0, 1441])
async def test_reschedule_rejects_minutes_out_of_range_without_writing(minutes: int) -> None:
    repository = FakeRepository()

    with pytest.raises(ValidationError):
        await use_case(repository).execute("f1", minutes)

    assert repository.calls == []


async def test_reschedule_unknown_flight_raises_not_found() -> None:
    repository = FakeRepository()

    with pytest.raises(NotFound):
        await use_case(repository).execute("missing", 5)

    assert repository.calls == [("missing", datetime(2026, 12, 12, 12, 5, tzinfo=UTC))]
