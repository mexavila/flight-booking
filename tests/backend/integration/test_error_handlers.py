"""Tests for the global exception handlers (P5.1): stable bodies, no stack traces."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.errors import register_exception_handlers
from app.domain.errors import NotFound


def _app_with(handler_route: object) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.add_api_route("/boom", handler_route, methods=["GET"])  # type: ignore[arg-type]
    return app


async def _get(app: FastAPI) -> object:
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get("/boom")


async def test_unhandled_error_returns_500_without_traceback() -> None:
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    response = await _get(_app_with(boom))  # type: ignore[arg-type]
    assert response.status_code == 500
    body = response.json()
    assert body == {"code": "INTERNAL_ERROR", "message": "Ocurrió un error inesperado"}
    assert "secret" not in response.text
    assert "Traceback" not in response.text


async def test_domain_error_maps_status_and_code() -> None:
    async def missing() -> None:
        raise NotFound("Vuelo no encontrado")

    response = await _get(_app_with(missing))  # type: ignore[arg-type]
    assert response.status_code == 404
    assert response.json() == {"code": "NOT_FOUND", "message": "Vuelo no encontrado"}


async def test_validation_error_is_generic_422() -> None:
    from fastapi import Query

    async def needs_query(q: int = Query(...)) -> dict[str, int]:
        return {"q": q}

    app = FastAPI()
    register_exception_handlers(app)
    app.add_api_route("/boom", needs_query, methods=["GET"])
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/boom")
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


async def test_domain_error_is_logged(caplog) -> None:
    async def missing() -> None:
        raise NotFound("Vuelo no encontrado")

    with caplog.at_level(logging.INFO, logger="flight_booking.errors"):
        await _get(_app_with(missing))  # type: ignore[arg-type]
    assert any("domain_error" in record.message for record in caplog.records)
