"""Flight domain entity and value objects."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class FlightStatus(StrEnum):
    SCHEDULED = "SCHEDULED"
    DELAYED = "DELAYED"
    CANCELLED = "CANCELLED"
    SOLD_OUT = "SOLD_OUT"

    @property
    def bookable(self) -> bool:
        """CANCELLED and SOLD_OUT flights cannot be locked/booked."""
        return self not in (FlightStatus.CANCELLED, FlightStatus.SOLD_OUT)


@dataclass(frozen=True)
class Flight:
    id: str
    origin: str
    destination: str
    departure_at: datetime
    price: int
    status: FlightStatus
    seat_rows: int
    seat_cols: str

    @property
    def total_seats(self) -> int:
        return self.seat_rows * len(self.seat_cols)
