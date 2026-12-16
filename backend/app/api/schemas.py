"""Pydantic DTOs (API boundary). Never expose ORM models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from app.domain.flights import Flight


class FlightStatusDTO(StrEnum):
    SCHEDULED = "SCHEDULED"
    DELAYED = "DELAYED"
    CANCELLED = "CANCELLED"
    SOLD_OUT = "SOLD_OUT"
    DEPARTED = "DEPARTED"


class FlightDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    origin: str
    destination: str
    departure_at: datetime
    price: int
    status: FlightStatusDTO
    seat_rows: int
    seat_cols: str
    delay_minutes: int = 0
    effective_departure_at: datetime | None = None

    @classmethod
    def from_domain(cls, flight: Flight) -> FlightDTO:
        return cls(
            id=flight.id,
            origin=flight.origin,
            destination=flight.destination,
            departure_at=flight.departure_at,
            price=flight.price,
            status=FlightStatusDTO(flight.status.value),
            seat_rows=flight.seat_rows,
            seat_cols=flight.seat_cols,
            delay_minutes=flight.delay_minutes,
            effective_departure_at=flight.effective_departure_at,
        )


class PaginatedFlightsDTO(BaseModel):
    items: list[FlightDTO]
    total: int
    page: int
    page_size: int
    total_pages: int


class ErrorBody(BaseModel):
    code: str
    message: str
    fields: dict[str, str] | None = None
