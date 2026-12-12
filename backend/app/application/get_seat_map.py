"""Build the seat map snapshot: DB booked ∪ Redis locks → per-seat state + occupancy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from app.domain.errors import NotFound
from app.domain.flights import Flight
from app.domain.lock_store import SeatLockStore
from app.domain.ports import FlightRepository
from app.domain.seats import SeatState, generate_layout


class BookedProvider(Protocol):
    """Returns booked seat numbers for a flight."""

    async def __call__(self, flight_id: str) -> list[str]: ...


class SeqProvider(Protocol):
    """Returns the current per-flight seq."""

    async def __call__(self, flight_id: str) -> int: ...


@dataclass(frozen=True)
class SeatView:
    seat: str
    state: SeatState
    locked_until: datetime | None = None
    mine: bool = False


@dataclass(frozen=True)
class SeatSnapshot:
    seats: list[SeatView]
    available: int
    locked: int
    booked: int
    total: int
    seq: int


def _to_iso(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=UTC)


async def build_snapshot(
    flight: Flight,
    session_id: str,
    lock_store: SeatLockStore,
    booked_provider: BookedProvider,
    seq_provider: SeqProvider,
) -> SeatSnapshot:
    now_ms = int(datetime.now(UTC).timestamp() * 1000)
    booked = set(await booked_provider(flight.id))
    locks = {info.seat: info for info in await lock_store.active_locks(flight.id, now_ms)}
    views: list[SeatView] = []
    available = locked = booked_count = 0
    for seat in generate_layout(flight.seat_rows, flight.seat_cols):
        if seat.number in booked:
            booked_count += 1
            views.append(SeatView(seat=seat.number, state=SeatState.BOOKED))
        elif seat.number in locks:
            info = locks[seat.number]
            locked += 1
            views.append(
                SeatView(
                    seat=seat.number,
                    state=SeatState.LOCKED,
                    locked_until=_to_iso(info.expires_at_ms),
                    mine=info.session_id == session_id,
                )
            )
        else:
            available += 1
            views.append(SeatView(seat=seat.number, state=SeatState.AVAILABLE))
    return SeatSnapshot(
        seats=views,
        available=available,
        locked=locked,
        booked=booked_count,
        total=flight.total_seats,
        seq=await seq_provider(flight.id),
    )


class GetSeatMap:
    def __init__(
        self,
        flights: FlightRepository,
        lock_store: SeatLockStore,
        booked_provider: BookedProvider,
        seq_provider: SeqProvider,
    ) -> None:
        self._flights = flights
        self._locks = lock_store
        self._booked = booked_provider
        self._seq = seq_provider

    async def execute(self, flight_id: str, session_id: str) -> SeatSnapshot:
        flight = await self._flights.get(flight_id)
        if flight is None:
            raise NotFound("Vuelo no encontrado")
        return await build_snapshot(flight, session_id, self._locks, self._booked, self._seq)
