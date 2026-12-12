"""SQLAlchemy ORM models (infrastructure only; never leaked to the API)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.flights import Flight, FlightStatus
from app.infrastructure.datetime_types import UTCDateTime
from app.infrastructure.db import Base


class FlightModel(Base):
    __tablename__ = "flights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    origin: Mapped[str] = mapped_column(String(3), index=True)
    destination: Mapped[str] = mapped_column(String(3), index=True)
    departure_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    price: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    seat_rows: Mapped[int] = mapped_column(Integer)
    seat_cols: Mapped[str] = mapped_column(String(8))
    delay_minutes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    def to_domain(self) -> Flight:
        departure = self.departure_at
        if departure.tzinfo is None:
            departure = departure.replace(tzinfo=UTC)
        return Flight(
            id=self.id,
            origin=self.origin,
            destination=self.destination,
            departure_at=departure,
            price=self.price,
            status=FlightStatus(self.status),
            seat_rows=self.seat_rows,
            seat_cols=self.seat_cols,
            delay_minutes=self.delay_minutes or 0,
        )


class BookingModel(Base):
    __tablename__ = "bookings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    flight_id: Mapped[str] = mapped_column(String(36), index=True)
    passenger_name: Mapped[str] = mapped_column(String(120))
    passenger_email: Mapped[str] = mapped_column(String(120))
    total: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(8), default="web", server_default="web")
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=lambda: datetime.now(UTC)
    )


class BookingSeatModel(Base):
    __tablename__ = "booking_seats"
    __table_args__ = (
        UniqueConstraint("flight_id", "seat_number", name="uq_booking_seats_flight_seat"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[str] = mapped_column(String(36), index=True)
    flight_id: Mapped[str] = mapped_column(String(36), index=True)
    seat_number: Mapped[str] = mapped_column(String(4))
