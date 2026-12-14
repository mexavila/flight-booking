"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.api.admin import router as admin_router
from app.api.bookings import router as bookings_router
from app.api.errors import register_exception_handlers
from app.api.flights import router as flights_router
from app.api.seats import router as seats_router
from app.api.ws import WsManager
from app.api.ws import router as ws_router
from app.application.admin.simulate import DemandSimulator
from app.application.admin.use_cases import AdminBookSeats, AdminLockSeats
from app.application.flight_departure_scheduler import FlightDepartureScheduler
from app.application.mark_flight_departed import MarkFlightDeparted
from app.config import Settings, get_settings
from app.infrastructure.clock import SystemClock
from app.infrastructure.rebuild import BookedSetRebuilder
from app.infrastructure.redis_broker import RedisEventBroker
from app.infrastructure.redis_client import create_redis
from app.infrastructure.redis_lock_store import RedisSeatLockStore
from app.infrastructure.session_scoped import SessionScopedBookings, SessionScopedFlights
from app.infrastructure.sweeper import LockSweeper, SqlFlightIdsProvider


def build_simulator(redis: Redis, settings: Settings) -> DemandSimulator:
    """App-wide demand simulator with session-per-operation adapters."""
    broker = RedisEventBroker(redis)
    locks = RedisSeatLockStore(redis, settings.max_seats_per_session)
    flights = SessionScopedFlights()
    bookings = SessionScopedBookings()
    departure_marker = MarkFlightDeparted(
        flights, locks, broker, bookings.booked_seats
    )
    return DemandSimulator(
        flights,  # type: ignore[arg-type]
        AdminBookSeats(
            flights, bookings, locks, broker, departure_marker=departure_marker
        ),  # type: ignore[arg-type]
        AdminLockSeats(
            flights,  # type: ignore[arg-type]
            bookings,  # type: ignore[arg-type]
            locks,
            broker,
            max_ttl_seconds=settings.admin_lock_ttl_max_seconds,
            departure_marker=departure_marker,
        ),
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    redis = create_redis()
    app.state.redis = redis
    app.state.ws_manager = WsManager(redis)
    sweeper = LockSweeper(
        RedisSeatLockStore(redis, settings.max_seats_per_session),
        RedisEventBroker(redis),
        settings.sweeper_interval_ms,
        SqlFlightIdsProvider(),
    )
    app.state.sweeper = sweeper
    await sweeper.start()
    app.state.simulator = build_simulator(redis, settings)
    departure_flights = SessionScopedFlights()
    departure_bookings = SessionScopedBookings()
    departure_marker = MarkFlightDeparted(
        departure_flights,
        RedisSeatLockStore(redis, settings.max_seats_per_session),
        RedisEventBroker(redis),
        departure_bookings.booked_seats,
        app.state.simulator.stop,
    )
    departure_scheduler = FlightDepartureScheduler(
        departure_flights,
        departure_marker,
        settings.departure_check_interval_ms,
        SystemClock(),
    )
    app.state.departure_scheduler = departure_scheduler
    await departure_scheduler.start()
    with suppress(Exception):  # DB may be unreachable in some test setups
        store = RedisSeatLockStore(redis, settings.max_seats_per_session)
        await BookedSetRebuilder(store).rebuild_all()
    try:
        yield
    finally:
        await departure_scheduler.stop()
        await app.state.simulator.stop_all()
        await sweeper.stop()
        await app.state.ws_manager.aclose()
        await redis.aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Flight Booking API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*", "X-Admin-Token"],
    )
    register_exception_handlers(app)
    app.include_router(flights_router)
    app.include_router(seats_router)
    app.include_router(bookings_router)
    app.include_router(admin_router)
    app.include_router(ws_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
