"""Admin endpoints (Phase 7 test tool). Every route is guarded by `X-Admin-Token`.

See `.agents/patterns/realtime-events-contract.md` → "Admin API" for the contract.
The simulation endpoints arrive in P7.6.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.admin_guard import require_admin_token
from app.api.admin_schemas import (
    AdminResultOut,
    BookSeatsIn,
    LockSeatsIn,
    ReleasedOut,
    ResetOut,
    SeatSelectorIn,
    SkippedSeatOut,
)
from app.api.deps import (
    AdminBookDep,
    AdminLockDep,
    AdminReleaseDep,
    AdminResetDep,
    UpdateStatusDep,
)
from app.api.schemas import ErrorBody, FlightDTO, FlightStatusDTO
from app.domain.flights import FlightStatus

_ADMIN_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorBody},
    404: {"model": ErrorBody},
    422: {"model": ErrorBody},
}

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin_token)],
)


class StatusUpdate(BaseModel):
    status: FlightStatusDTO
    delay_minutes: int = Field(default=0, ge=0)


def _result(out: Any) -> AdminResultOut:
    return AdminResultOut(
        requested=out.requested,
        applied=out.applied,
        skipped=[SkippedSeatOut(seat=s.seat, reason=s.reason) for s in out.skipped],
        booking_code=out.booking_code,
    )


@router.patch(
    "/flights/{flight_id}/status",
    response_model=FlightDTO,
    responses=_ADMIN_ERRORS,
)
async def update_status(
    flight_id: str, body: StatusUpdate, use_case: UpdateStatusDep
) -> FlightDTO:
    flight = await use_case.execute(
        flight_id, FlightStatus(body.status.value), delay_minutes=body.delay_minutes
    )
    return FlightDTO.from_domain(flight)


@router.post(
    "/flights/{flight_id}/seats/book",
    response_model=AdminResultOut,
    responses=_ADMIN_ERRORS,
)
async def book_seats(
    flight_id: str, body: BookSeatsIn, use_case: AdminBookDep
) -> AdminResultOut:
    return _result(await use_case.execute(flight_id, body.to_domain(), force=body.force))


@router.post(
    "/flights/{flight_id}/seats/lock",
    response_model=AdminResultOut,
    responses=_ADMIN_ERRORS,
)
async def lock_seats(
    flight_id: str, body: LockSeatsIn, use_case: AdminLockDep
) -> AdminResultOut:
    return _result(
        await use_case.execute(
            flight_id, body.to_domain(), ttl_seconds=body.ttl_seconds, force=body.force
        )
    )


@router.post(
    "/flights/{flight_id}/seats/release",
    response_model=ReleasedOut,
    responses=_ADMIN_ERRORS,
)
async def release_seats(
    flight_id: str, body: SeatSelectorIn, use_case: AdminReleaseDep
) -> ReleasedOut:
    return ReleasedOut(released=await use_case.execute(flight_id, body.to_domain()))


@router.post(
    "/flights/{flight_id}/reset",
    response_model=ResetOut,
    responses=_ADMIN_ERRORS,
)
async def reset_flight(flight_id: str, use_case: AdminResetDep) -> ResetOut:
    result = await use_case.execute(flight_id)
    return ResetOut(
        cleared_bookings=result.cleared_bookings, cleared_locks=result.cleared_locks
    )
