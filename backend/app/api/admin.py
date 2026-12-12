"""Demo admin endpoints (Phase 7 test tool — guarded by `X-Admin-Token`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.admin_guard import require_admin_token
from app.api.deps import UpdateStatusDep
from app.api.schemas import ErrorBody, FlightDTO, FlightStatusDTO
from app.domain.flights import FlightStatus

router = APIRouter(
    prefix="/api/admin/flights",
    tags=["admin"],
    dependencies=[Depends(require_admin_token)],
)


class StatusUpdate(BaseModel):
    status: FlightStatusDTO


@router.patch(
    "/{flight_id}/status",
    response_model=FlightDTO,
    responses={
        401: {"model": ErrorBody},
        404: {"model": ErrorBody},
        422: {"model": ErrorBody},
    },
)
async def update_status(
    flight_id: str, body: StatusUpdate, use_case: UpdateStatusDep
) -> FlightDTO:
    flight = await use_case.execute(flight_id, FlightStatus(body.status.value))
    return FlightDTO.from_domain(flight)
