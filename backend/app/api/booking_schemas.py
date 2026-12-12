"""Booking DTOs and request validation."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.domain.bookings import Booking
from app.domain.payments import CardDetails

_EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class PassengerIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(pattern=_EMAIL_RE)


class CardIn(BaseModel):
    number: str
    expiry: str
    cvv: str

    @field_validator("number")
    @classmethod
    def _number_format(cls, value: str) -> str:
        digits = "".join(c for c in value if c.isdigit())
        if len(digits) != 16:
            raise ValueError("El número de tarjeta debe tener 16 dígitos")
        return value

    @field_validator("expiry")
    @classmethod
    def _expiry_format(cls, value: str) -> str:
        parts = value.split("/")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise ValueError("La fecha debe tener formato MM/YY")
        return value

    @field_validator("cvv")
    @classmethod
    def _cvv_format(cls, value: str) -> str:
        if not (value.isdigit() and len(value) == 3):
            raise ValueError("El CVV debe tener 3 dígitos")
        return value

    def to_domain(self) -> CardDetails:
        return CardDetails(number=self.number, expiry=self.expiry, cvv=self.cvv)


class ConfirmBookingIn(BaseModel):
    flight_id: str
    seats: list[str] = Field(min_length=1, max_length=4)
    passenger: PassengerIn
    payment: CardIn


class BookingDTO(BaseModel):
    code: str
    flight_id: str
    seats: list[str]
    passenger_name: str
    passenger_email: str
    total: int
    created_at: datetime

    @classmethod
    def from_domain(cls, booking: Booking) -> BookingDTO:
        return cls(
            code=booking.code,
            flight_id=booking.flight_id,
            seats=booking.seats,
            passenger_name=booking.passenger.name,
            passenger_email=booking.passenger.email,
            total=booking.total,
            created_at=booking.created_at,
        )
