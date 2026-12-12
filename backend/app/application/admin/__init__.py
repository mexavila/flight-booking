"""Admin use cases (Phase 7): a test tool to drive real-time behaviour.

They reuse the SAME ports and adapters as the user flows (`SeatLockStore`,
`BookingRepository`, `EventPublisher`), so no business rule is duplicated and the DB
`UNIQUE(flight_id, seat_number)` stays the last line of defense.
"""

from app.application.admin.reset_flight import AdminResetFlight, ResetResult
from app.application.admin.selector import SeatSelector, SeatSelectorResolver, SeatStatus
from app.application.admin.simulate import DemandSimulator, SimulationInfo, SimulationRequest
from app.application.admin.use_cases import (
    ADMIN_PASSENGER,
    AdminBookSeats,
    AdminLockSeats,
    AdminReleaseSeats,
    AdminResult,
    SkippedSeat,
)

__all__ = [
    "ADMIN_PASSENGER",
    "AdminBookSeats",
    "AdminLockSeats",
    "AdminReleaseSeats",
    "AdminResetFlight",
    "AdminResult",
    "ResetResult",
    "SeatSelector",
    "SeatSelectorResolver",
    "SeatStatus",
    "SkippedSeat",
    "DemandSimulator",
    "SimulationInfo",
    "SimulationRequest",
]
