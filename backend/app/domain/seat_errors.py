"""Seat-related domain errors mapped to HTTP."""

from __future__ import annotations

from app.domain.errors import DomainError


class SeatLockedError(DomainError):
    code = "SEAT_LOCKED"
    status_code = 409


class SeatBookedError(DomainError):
    code = "SEAT_BOOKED"
    status_code = 409


class NotOwnerError(DomainError):
    code = "NOT_OWNER"
    status_code = 403


class MaxSeatsError(DomainError):
    code = "MAX_SEATS"
    status_code = 422


class FlightNotBookableError(DomainError):
    code = "FLIGHT_NOT_BOOKABLE"
    status_code = 409


class FlightDepartedError(DomainError):
    code = "FLIGHT_DEPARTED"
    status_code = 409


class InvalidSeatError(DomainError):
    code = "SEAT_INVALID"
    status_code = 422


class LockExpiredError(DomainError):
    code = "LOCK_EXPIRED"
    status_code = 410


class PaymentDeclinedError(DomainError):
    code = "PAYMENT_DECLINED"
    status_code = 402
