"""Integration: POST /api/bookings happy path and every error; GET ticket by code."""

import logging
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models import BookingModel, FlightModel
from app.infrastructure.seed import seed_flights

A = {"X-Session-Id": "sess-a"}
B = {"X-Session-Id": "sess-b"}

GOOD_CARD = {"card_number": "4111111111111111", "expiry": "12/30", "cvv": "123"}
DECLINED_CARD = {"card_number": "4000000000000002", "expiry": "12/30", "cvv": "123"}
PASSENGER = {"name": "Ana Pérez", "email": "ana@example.com"}


def _body(fid: str, seats: list[str], card: dict = GOOD_CARD) -> dict:
    return {
        "flight_id": fid,
        "seats": seats,
        "passenger": PASSENGER.copy(),
        "payment": card.copy(),
    }


async def _flight(api_client: AsyncClient, db_session: AsyncSession) -> dict:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    return next(f for f in flights if f["seat_rows"] == 30)


async def test_booking_happy_path_returns_code_and_ticket(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    lock = await api_client.post(f"/api/flights/{flight['id']}/seats/1A/lock", headers=A)
    assert lock.status_code == 200

    response = await api_client.post("/api/bookings", json=_body(flight["id"], ["1A"]), headers=A)
    assert response.status_code == 201
    body = response.json()
    assert body["code"].startswith("FB-")
    assert body["seats"] == ["1A"]
    assert body["total"] == flight["price"]

    ticket = await api_client.get(f"/api/bookings/{body['code']}")
    assert ticket.status_code == 200
    assert ticket.json()["code"] == body["code"]

    seats = (await api_client.get(f"/api/flights/{flight['id']}/seats", headers=A)).json()
    seat = next(s for s in seats["seats"] if s["seat"] == "1A")
    assert seat["state"] == "BOOKED"


async def test_booking_without_lock_is_410(api_client: AsyncClient, db_session: AsyncSession) -> None:
    flight = await _flight(api_client, db_session)
    response = await api_client.post("/api/bookings", json=_body(flight["id"], ["2A"]), headers=A)
    assert response.status_code == 410
    assert response.json()["code"] == "LOCK_EXPIRED"


async def test_booking_declined_card_is_402(api_client: AsyncClient, db_session: AsyncSession) -> None:
    flight = await _flight(api_client, db_session)
    await api_client.post(f"/api/flights/{flight['id']}/seats/2B/lock", headers=A)
    response = await api_client.post(
        "/api/bookings", json=_body(flight["id"], ["2B"], DECLINED_CARD), headers=A
    )
    assert response.status_code == 402
    assert response.json()["code"] == "PAYMENT_DECLINED"


async def test_booking_other_sessions_lock_is_410(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    await api_client.post(f"/api/flights/{flight['id']}/seats/3C/lock", headers=A)
    response = await api_client.post("/api/bookings", json=_body(flight["id"], ["3C"]), headers=B)
    assert response.status_code == 410


async def test_booking_with_valid_lock_after_departure_is_409(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    lock = await api_client.post(f"/api/flights/{flight['id']}/seats/1A/lock", headers=A)
    assert lock.status_code == 200
    model = await db_session.get(FlightModel, flight["id"])
    assert model is not None
    model.departure_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.commit()

    response = await api_client.post("/api/bookings", json=_body(flight["id"], ["1A"]), headers=A)

    assert response.status_code == 409
    assert response.json()["code"] == "FLIGHT_DEPARTED"


async def test_booking_invalid_payload_is_422(api_client: AsyncClient, db_session: AsyncSession) -> None:
    flight = await _flight(api_client, db_session)
    bad_card = {"card_number": "123", "expiry": "12/30", "cvv": "123"}
    response = await api_client.post(
        "/api/bookings", json=_body(flight["id"], ["4A"], bad_card), headers=A
    )
    assert response.status_code == 422
    assert response.json() == {
        "code": "VALIDATION_ERROR",
        "message": "Revisa los datos del pago.",
        "fields": {"card_number": "El número debe tener 16 dígitos."},
    }


@pytest.mark.parametrize(
    ("section", "field", "value", "expected"),
    [
        ("passenger", "name", "Juan2", "Usa solo letras (mínimo 2)."),
        (
            "passenger",
            "email",
            "ana@correo",
            "Ingresa un correo válido, por ejemplo nombre@dominio.com.",
        ),
        ("payment", "expiry", "13/30", "Mes inválido (01–12)."),
        ("payment", "cvv", "12", "El CVV debe tener 3 o 4 dígitos."),
    ],
)
async def test_booking_validation_returns_field_errors(
    api_client: AsyncClient,
    db_session: AsyncSession,
    section: str,
    field: str,
    value: str,
    expected: str,
) -> None:
    flight = await _flight(api_client, db_session)
    body = _body(flight["id"], ["4A"])
    body[section][field] = value

    response = await api_client.post("/api/bookings", json=body, headers=A)

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["message"] == "Revisa los datos del pago."
    assert response.json()["fields"] == {field: expected}


async def test_booking_normalizes_passenger_and_does_not_store_or_log_card_data(
    api_client: AsyncClient,
    db_session: AsyncSession,
    caplog,
) -> None:
    flight = await _flight(api_client, db_session)
    await api_client.post(f"/api/flights/{flight['id']}/seats/4A/lock", headers=A)
    body = _body(
        flight["id"],
        ["4A"],
        {
            "card_number": "4111-1111 1111-1111",
            "expiry": "12/30",
            "cvv": "9876",
        },
    )
    body["passenger"] = {"name": "  María   José ", "email": " MARIA@EXAMPLE.COM "}

    with caplog.at_level(logging.INFO):
        response = await api_client.post("/api/bookings", json=body, headers=A)

    assert response.status_code == 201
    ticket = (await api_client.get(f"/api/bookings/{response.json()['code']}")).json()
    assert ticket["passenger_name"] == "María José"
    assert ticket["passenger_email"] == "maria@example.com"
    assert "4111111111111111" not in caplog.text
    assert "9876" not in caplog.text

    booking = await db_session.scalar(
        select(BookingModel).where(BookingModel.code == response.json()["code"])
    )
    assert booking is not None
    stored_values = " ".join(
        str(getattr(booking, column.name))
        for column in BookingModel.__table__.columns
    )
    assert "4111111111111111" not in stored_values
    assert "9876" not in stored_values
    assert not {"card_number", "cvv"} & {
        column.name for column in BookingModel.__table__.columns
    }


async def test_unknown_ticket_code_is_404(api_client: AsyncClient) -> None:
    response = await api_client.get("/api/bookings/FB-NOPE00")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
