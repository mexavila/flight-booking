"""Seat map DTOs."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.application.get_seat_map import SeatSnapshot
from app.domain.seats import SeatState


class SeatDTO(BaseModel):
    seat: str
    state: SeatState
    locked_until: datetime | None = None
    mine: bool = False


class OccupancyDTO(BaseModel):
    available: int
    locked: int
    booked: int
    total: int


class SeatMapDTO(BaseModel):
    seats: list[SeatDTO]
    occupancy: OccupancyDTO
    seq: int

    @classmethod
    def from_snapshot(cls, snapshot: SeatSnapshot) -> SeatMapDTO:
        return cls(
            seats=[
                SeatDTO(
                    seat=s.seat, state=s.state, locked_until=s.locked_until, mine=s.mine
                )
                for s in snapshot.seats
            ],
            occupancy=OccupancyDTO(
                available=snapshot.available,
                locked=snapshot.locked,
                booked=snapshot.booked,
                total=snapshot.total,
            ),
            seq=snapshot.seq,
        )
