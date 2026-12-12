"""Seat domain: layout generation and seat state."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class SeatState(StrEnum):
    AVAILABLE = "AVAILABLE"
    LOCKED = "LOCKED"
    BOOKED = "BOOKED"


@dataclass(frozen=True)
class Seat:
    number: str  # e.g. "12A"
    row: int
    column: str


def generate_layout(rows: int, cols: str) -> list[Seat]:
    """Row-major list of seats: '<row><letter>' (e.g. 1A..30F for 30×ABCDEF)."""
    seats: list[Seat] = []
    for row in range(1, rows + 1):
        for col in cols:
            seats.append(Seat(number=f"{row}{col}", row=row, column=col))
    return seats


def is_valid_seat(rows: int, cols: str, seat_number: str) -> bool:
    for seat in generate_layout(rows, cols):
        if seat.number == seat_number:
            return True
    return False


def aisle_split(cols: str) -> int:
    """Index after which an aisle gap is rendered (after the middle column)."""
    return (len(cols) + 1) // 2
