"""Seat map + lock/release REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Header
from pydantic import BaseModel

from app.api.deps import LockSeatDep, OccupancyDep, RateLimiterDep, ReleaseSeatDep, SeatMapDep
from app.api.schemas import ErrorBody
from app.api.seat_schemas import OccupancyDTO, SeatMapDTO

router = APIRouter(prefix="/api/flights", tags=["seats"])

_LOCK_RESPONSES: dict[int | str, dict[str, object]] = {
    403: {"model": ErrorBody},
    404: {"model": ErrorBody},
    409: {"model": ErrorBody},
    422: {"model": ErrorBody},
    429: {"model": ErrorBody},
}


class LockResponse(BaseModel):
    expires_at_ms: int


@router.get(
    "/{flight_id}/seats",
    response_model=SeatMapDTO,
    responses={404: {"model": ErrorBody}},
)
async def get_seats(
    flight_id: str,
    use_case: SeatMapDep,
    x_session_id: str = Header(default="anonymous", alias="X-Session-Id"),
) -> SeatMapDTO:
    snapshot = await use_case.execute(flight_id, x_session_id)
    return SeatMapDTO.from_snapshot(snapshot)


@router.get(
    "/{flight_id}/occupancy",
    response_model=OccupancyDTO,
    responses={404: {"model": ErrorBody}},
)
async def get_occupancy(flight_id: str, use_case: OccupancyDep) -> OccupancyDTO:
    occupancy = await use_case.execute(flight_id)
    return OccupancyDTO(
        available=occupancy.available,
        locked=occupancy.locked,
        booked=occupancy.booked,
        total=occupancy.total,
    )


@router.post(
    "/{flight_id}/seats/{seat}/lock",
    response_model=LockResponse,
    responses=_LOCK_RESPONSES,
)
async def lock_seat(
    flight_id: str,
    seat: str,
    use_case: LockSeatDep,
    rate_limiter: RateLimiterDep,
    x_session_id: str = Header(default="anonymous", alias="X-Session-Id"),
) -> LockResponse:
    await rate_limiter.check(f"lock:{x_session_id}")
    expires = await use_case.execute(flight_id, seat, x_session_id)
    return LockResponse(expires_at_ms=expires)


@router.delete("/{flight_id}/seats/{seat}/lock", status_code=204, responses=_LOCK_RESPONSES)
async def release_seat(
    flight_id: str,
    seat: str,
    use_case: ReleaseSeatDep,
    x_session_id: str = Header(default="anonymous", alias="X-Session-Id"),
) -> None:
    await use_case.execute(flight_id, seat, x_session_id)
