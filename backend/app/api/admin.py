"""Admin endpoints (Phase 7 test tool). Every route is guarded by `X-Admin-Token`.

See `.agents/patterns/realtime-events-contract.md` → "Admin API" for the contract.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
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
    RescheduleFlightDep,
    SimulatorDep,
    UpdateStatusDep,
)
from app.api.schemas import ErrorBody, FlightDTO, FlightStatusDTO
from app.application.admin.simulate import DemandSimulator, SimulationRequest
from app.domain.flights import FlightStatus

_ADMIN_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorBody},
    404: {"model": ErrorBody},
    409: {"model": ErrorBody},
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


class RescheduleIn(BaseModel):
    minutes_from_now: int = Field(ge=1, le=1440)


class SimulationIn(BaseModel):
    action: str = Field(pattern="^(start|stop)$")
    mode: str = Field(default="mixed", pattern="^(book|lock|mixed)$")
    interval_ms: int = Field(default=1000, ge=200, le=10_000)


class SimulationOut(BaseModel):
    running: bool
    mode: str
    interval_ms: int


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
    "/flights/{flight_id}/reschedule",
    response_model=FlightDTO,
    responses=_ADMIN_ERRORS,
)
async def reschedule_flight(
    flight_id: str,
    body: RescheduleIn,
    use_case: RescheduleFlightDep,
) -> FlightDTO:
    flight = await use_case.execute(flight_id, body.minutes_from_now)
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


@router.post(
    "/flights/{flight_id}/simulate",
    response_model=SimulationOut,
    responses=_ADMIN_ERRORS,
)
async def simulate(
    flight_id: str,
    body: SimulationIn,
    request: Request,
    use_case: SimulatorDep,
) -> SimulationOut:
    simulator = _shared_simulator(request, use_case)
    if body.action == "stop":
        await simulator.stop(flight_id)
        return SimulationOut(running=False, mode=body.mode, interval_ms=body.interval_ms)
    info = await simulator.start(
        SimulationRequest(flight_id=flight_id, mode=body.mode, interval_ms=body.interval_ms)  # type: ignore[arg-type]
    )
    return SimulationOut(running=True, mode=info.mode, interval_ms=info.interval_ms)


@router.get("/simulations", response_model=list[dict[str, Any]])
async def list_simulations(request: Request, use_case: SimulatorDep) -> list[dict[str, Any]]:
    return [info.as_dict() for info in _shared_simulator(request, use_case).list()]


def _shared_simulator(request: Request, fallback: DemandSimulator) -> DemandSimulator:
    """Use the app-wide simulator (so lifespan can stop it); fall back in tests."""
    shared = getattr(request.app.state, "simulator", None)
    return shared if shared is not None else fallback
