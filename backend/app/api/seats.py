"""Seat map REST endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Header

from app.api.deps import SeatMapDep
from app.api.schemas import ErrorBody
from app.api.seat_schemas import SeatMapDTO

router = APIRouter(prefix="/api/flights", tags=["seats"])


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
