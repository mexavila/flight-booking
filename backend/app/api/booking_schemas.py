"""Booking DTOs and request validation."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from app.domain.bookings import Booking
from app.domain.payments import CardDetails
from app.domain.ports import Clock
from app.domain.time import bogota_today

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
_INVALID_NAME = "Usa solo letras (mínimo 2)."
_INVALID_EMAIL = "Ingresa un correo válido, por ejemplo nombre@dominio.com."


class PassengerIn(BaseModel):
    name: str
    email: str

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("Ingresa el nombre del pasajero.")
        letters = sum(
            unicodedata.category(character).startswith("L") for character in normalized
        )
        valid_characters = all(
            unicodedata.category(character).startswith("L")
            or character.isspace()
            or character in "'’-"
            for character in normalized
        )
        if not (2 <= len(normalized) <= 60 and letters >= 2 and valid_characters):
            raise ValueError(_INVALID_NAME)
        return normalized

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("Ingresa tu correo.")
        if (
            len(normalized) > 254
            or ".." in normalized
            or not _EMAIL_RE.fullmatch(normalized)
        ):
            raise ValueError(_INVALID_EMAIL)
        return normalized


class CardIn(BaseModel):
    card_number: str
    expiry: str
    cvv: str

    @field_validator("card_number")
    @classmethod
    def _number_format(cls, value: str) -> str:
        digits = re.sub(r"[^0-9]", "", value)
        if not digits:
            raise ValueError("Ingresa el número de tarjeta.")
        if len(digits) != 16:
            raise ValueError("El número debe tener 16 dígitos.")
        return digits

    @field_validator("expiry")
    @classmethod
    def _expiry_format(cls, value: str, info: ValidationInfo) -> str:
        if not value:
            raise ValueError("Ingresa el vencimiento.")
        if not re.fullmatch(r"[0-9]{2}/[0-9]{2}", value):
            raise ValueError("Usa el formato MM/YY.")
        month = int(value[:2])
        if not 1 <= month <= 12:
            raise ValueError("Mes inválido (01–12).")

        context = info.context
        clock: Clock | None = context.get("clock") if isinstance(context, dict) else None
        if clock is not None:
            today = bogota_today(clock.now())
            expiry_year = 2000 + int(value[3:])
            current_month_index = today.year * 12 + today.month
            expiry_month_index = expiry_year * 12 + month
            if expiry_month_index < current_month_index:
                raise ValueError("La tarjeta está vencida.")
            if expiry_month_index > current_month_index + 20 * 12:
                raise ValueError("Fecha de vencimiento no válida.")
        return value

    @field_validator("cvv")
    @classmethod
    def _cvv_format(cls, value: str) -> str:
        if not value:
            raise ValueError("Ingresa el CVV.")
        if not re.fullmatch(r"[0-9]{3,4}", value):
            raise ValueError("El CVV debe tener 3 o 4 dígitos.")
        return value

    def to_domain(self) -> CardDetails:
        return CardDetails(number=self.card_number, expiry=self.expiry, cvv=self.cvv)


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
