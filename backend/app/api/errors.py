"""Map domain errors to HTTP responses and log everything, never leaking stack traces."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.domain.errors import DomainError

logger = logging.getLogger("flight_booking.errors")


def _context(request: Request) -> dict[str, str]:
    return {
        "method": request.method,
        "path": request.url.path,
        "session_id": request.headers.get("X-Session-Id", "-"),
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain_error(request: Request, exc: DomainError) -> JSONResponse:
        logger.info(
            "domain_error code=%s status=%s path=%s session=%s",
            exc.code,
            exc.status_code,
            request.url.path,
            _context(request)["session_id"],
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        logger.info(
            "validation_error path=%s session=%s errors=%d",
            request.url.path,
            _context(request)["session_id"],
            len(exc.errors()),
        )
        content: dict[str, object] = {
            "code": "VALIDATION_ERROR",
            "message": "Datos de entrada inválidos",
        }
        if request.url.path == "/api/bookings":
            allowed_fields = {"name", "email", "card_number", "expiry", "cvv"}
            fields: dict[str, str] = {}
            for error in exc.errors():
                location = error.get("loc", ())
                field = str(location[-1]) if location else ""
                if field not in allowed_fields:
                    continue
                context = error.get("ctx")
                message = (
                    str(context["error"])
                    if context and "error" in context
                    else str(error["msg"])
                )
                fields.setdefault(field, message)
            if fields:
                content["message"] = "Revisa los datos del pago."
                content["fields"] = fields
        return JSONResponse(status_code=422, content=content)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_error path=%s session=%s error=%s",
            request.url.path,
            _context(request)["session_id"],
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=500,
            content={"code": "INTERNAL_ERROR", "message": "Ocurrió un error inesperado"},
        )
