"""Flight domain entity and value objects."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum


class FlightStatus(StrEnum):
    SCHEDULED = "SCHEDULED"
    DELAYED = "DELAYED"
    CANCELLED = "CANCELLED"
    SOLD_OUT = "SOLD_OUT"
    DEPARTED = "DEPARTED"

    @property
    def bookable(self) -> bool:
        """CANCELLED, SOLD_OUT, and DEPARTED flights cannot be locked/booked."""
        return self not in (
            FlightStatus.CANCELLED,
            FlightStatus.SOLD_OUT,
            FlightStatus.DEPARTED,
        )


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
    delay_minutes: int = 0

    @property
    def total_seats(self) -> int:
        return self.seat_rows * len(self.seat_cols)

    @property
    def effective_departure_at(self) -> datetime:
        """Scheduled departure plus the admin delay."""
        return self.departure_at + timedelta(minutes=self.delay_minutes)

    def is_departed(self, now: datetime) -> bool:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("now must be timezone-aware")
        if self.departure_at.tzinfo is None or self.departure_at.utcoffset() is None:
            raise ValueError("departure_at must be timezone-aware")
        if self.status is FlightStatus.DEPARTED:
            return True
        if self.status is FlightStatus.CANCELLED:
            return False
        return now >= self.effective_departure_at

    def with_status(self, status: FlightStatus, delay_minutes: int = 0) -> Flight:
        return replace(self, status=status, delay_minutes=delay_minutes)
