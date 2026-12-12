"""Booking REST endpoints: confirm purchase and fetch a ticket by code."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Header
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError as PydanticValidationError

from app.api.booking_schemas import BookingDTO, ConfirmBookingIn
from app.api.deps import ClockDep, ConfirmBookingDep, GetBookingDep
from app.api.schemas import ErrorBody
from app.domain.bookings import Passenger

router = APIRouter(prefix="/api/bookings", tags=["bookings"])

_CONFIRM_RESPONSES: dict[int | str, dict[str, Any]] = {
    402: {"model": ErrorBody},
    404: {"model": ErrorBody},
    409: {"model": ErrorBody},
    410: {"model": ErrorBody},
    422: {"model": ErrorBody},
}


@router.post("", status_code=201, response_model=BookingDTO, responses=_CONFIRM_RESPONSES)
async def confirm_booking(
    body: ConfirmBookingIn,
    use_case: ConfirmBookingDep,
    clock: ClockDep,
    x_session_id: str = Header(default="anonymous", alias="X-Session-Id"),
) -> BookingDTO:
    try:
        body = ConfirmBookingIn.model_validate(
            body.model_dump(), context={"clock": clock}
        )
    except PydanticValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    booking = await use_case.execute(
        flight_id=body.flight_id,
        seats=body.seats,
        passenger=Passenger(name=body.passenger.name, email=body.passenger.email),
        card=body.payment.to_domain(),
        session_id=x_session_id,
    )
    return BookingDTO.from_domain(booking)


@router.get("/{code}", response_model=BookingDTO, responses={404: {"model": ErrorBody}})
async def get_booking(code: str, use_case: GetBookingDep) -> BookingDTO:
    booking = await use_case.execute(code)
    return BookingDTO.from_domain(booking)
