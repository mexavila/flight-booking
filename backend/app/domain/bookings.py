"""Booking domain entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Passenger:
    name: str
    email: str


@dataclass(frozen=True)
class Booking:
    id: str
    code: str
    flight_id: str
    seats: list[str]
    passenger: Passenger
    total: int
    created_at: datetime
