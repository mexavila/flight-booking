"""Seat layout unit tests (P2.1)."""

from __future__ import annotations

from app.domain.seats import SeatState, aisle_split, generate_layout, is_valid_seat


def test_layout_30x6_has_180_seats() -> None:
    seats = generate_layout(30, "ABCDEF")
    assert len(seats) == 180
    assert seats[0].number == "1A"
    assert seats[-1].number == "30F"


def test_layout_20x4_has_80_seats() -> None:
    seats = generate_layout(20, "ABCD")
    assert len(seats) == 80
    assert seats[-1].number == "20D"


def test_is_valid_seat() -> None:
    assert is_valid_seat(30, "ABCDEF", "12C") is True
    assert is_valid_seat(30, "ABCDEF", "31A") is False
    assert is_valid_seat(30, "ABCDEF", "12Z") is False


def test_aisle_split_after_middle() -> None:
    assert aisle_split("ABCDEF") == 3
    assert aisle_split("ABCD") == 2


def test_seat_state_values() -> None:
    assert [s.value for s in SeatState] == ["AVAILABLE", "LOCKED", "BOOKED"]
