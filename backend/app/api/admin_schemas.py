"""Admin DTOs (Phase 7): seat selector and result shapes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.application.admin.selector import SeatSelector


class SeatSelectorIn(BaseModel):
    """`{seats:[...]}` **or** `{count, pick}` **or** `{all:true}`."""

    seats: list[str] | None = None
    count: int | None = Field(default=None, ge=1, le=1000)
    pick: Literal["random", "first"] = "first"
    all: bool = False

    @model_validator(mode="after")
    def _exactly_one_mode(self) -> SeatSelectorIn:
        used = [self.seats is not None, self.count is not None, self.all]
        if sum(used) != 1:
            raise ValueError("Usa exactamente uno de: seats, count o all")
        return self

    def to_domain(self) -> SeatSelector:
        return SeatSelector(seats=self.seats, count=self.count, pick=self.pick, all=self.all)


class BookSeatsIn(SeatSelectorIn):
    force: bool = False


class LockSeatsIn(SeatSelectorIn):
    force: bool = False
    ttl_seconds: int = Field(default=420, ge=5, le=3600)


class SkippedSeatOut(BaseModel):
    seat: str
    reason: str


class AdminResultOut(BaseModel):
    requested: int
    applied: list[str]
    skipped: list[SkippedSeatOut]
    booking_code: str | None = None


class ReleasedOut(BaseModel):
    released: list[str]


class ResetOut(BaseModel):
    cleared_bookings: int
    cleared_locks: int
