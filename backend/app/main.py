"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.errors import register_exception_handlers
from app.api.flights import router as flights_router
from app.api.seats import router as seats_router
from app.api.ws import WsManager
from app.api.ws import router as ws_router
from app.config import get_settings
from app.infrastructure.redis_client import create_redis


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    redis = create_redis()
    app.state.redis = redis
    app.state.ws_manager = WsManager(redis)
    try:
        yield
    finally:
        await app.state.ws_manager.aclose()
        await redis.aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Flight Booking API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(flights_router)
    app.include_router(seats_router)
    app.include_router(admin_router)
    app.include_router(ws_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
