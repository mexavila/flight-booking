"""Resolve an admin seat selector (`seats` | `count`+`pick` | `all`) to target seats.

The resolver reports **every** asked seat (available or not) so the use cases can emit an
explicit `skipped` entry with the right reason (`SEAT_BOOKED` / `SEAT_LOCKED_BY_OTHER`).
It never decides business outcomes by itself — it only reads state through the ports.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Literal, Protocol

Pick = Literal["random", "first"]


class BookedSeatsProvider(Protocol):
    async def __call__(self, flight_id: str) -> list[str]: ...


@dataclass(frozen=True)
class LockInfoLike:
    seat: str
    session_id: str


@dataclass(frozen=True)
class SeatSelector:
    """Body of the admin book/lock/release calls."""

    seats: list[str] | None = None
    count: int | None = None
    pick: Pick = "first"
    all: bool = False


@dataclass(frozen=True)
class SeatStatus:
    """Current state of every seat the admin asked for."""

    available: list[str] = field(default_factory=list)
    booked: list[str] = field(default_factory=list)
    locked_by_other: list[str] = field(default_factory=list)

    def skipped(self) -> list[tuple[str, str]]:
        return [(s, "SEAT_BOOKED") for s in self.booked] + [
            (s, "SEAT_LOCKED_BY_OTHER") for s in self.locked_by_other
        ]


class SeatSelectorResolver:
    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()

    def resolve(
        self,
        seat_order: list[str],
        booked: set[str],
        locked_by_others: set[str],
        selector: SeatSelector,
    ) -> SeatStatus:
        """Turn the selector into an explicit SeatStatus (available vs skipped)."""
        if selector.seats is not None:
            return self._classify(selector.seats, booked, locked_by_others)

        free = [s for s in seat_order if s not in booked and s not in locked_by_others]
        if not selector.all:
            wanted = int(selector.count or 0)
            if selector.pick == "random":
                free = list(free)
                self._rng.shuffle(free)
            free = free[:wanted]
        return self._classify(free, booked, locked_by_others)

    @staticmethod
    def _classify(
        seats: list[str], booked: set[str], locked_by_others: set[str]
    ) -> SeatStatus:
        status = SeatStatus()
        for seat in seats:
            if seat in booked:
                status.booked.append(seat)
            elif seat in locked_by_others:
                status.locked_by_other.append(seat)
            else:
                status.available.append(seat)
        return status
