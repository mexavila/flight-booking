"""Demo admin endpoints (no auth in scope)."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import UpdateStatusDep
from app.api.schemas import ErrorBody, FlightDTO, FlightStatusDTO
from app.domain.flights import FlightStatus

router = APIRouter(prefix="/api/admin/flights", tags=["admin"])


class StatusUpdate(BaseModel):
    status: FlightStatusDTO


@router.patch(
    "/{flight_id}/status", response_model=FlightDTO, responses={404: {"model": ErrorBody}}
)
async def update_status(flight_id: str, body: StatusUpdate, use_case: UpdateStatusDep) -> FlightDTO:
    flight = await use_case.execute(flight_id, FlightStatus(body.status.value))
    return FlightDTO.from_domain(flight)
