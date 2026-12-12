"""Integration: POST /api/bookings happy path and every error; GET ticket by code."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.models import FlightModel
from app.infrastructure.seed import seed_flights

A = {"X-Session-Id": "sess-a"}
B = {"X-Session-Id": "sess-b"}

GOOD_CARD = {"number": "4111111111111111", "expiry": "12/30", "cvv": "123"}
DECLINED_CARD = {"number": "4000000000000002", "expiry": "12/30", "cvv": "123"}
PASSENGER = {"name": "Ana Pérez", "email": "ana@example.com"}


def _body(fid: str, seats: list[str], card: dict = GOOD_CARD) -> dict:
    return {"flight_id": fid, "seats": seats, "passenger": PASSENGER, "payment": card}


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
    bad_card = {"number": "123", "expiry": "12/30", "cvv": "123"}
    response = await api_client.post(
        "/api/bookings", json=_body(flight["id"], ["4A"], bad_card), headers=A
    )
    assert response.status_code == 422


async def test_unknown_ticket_code_is_404(api_client: AsyncClient) -> None:
    response = await api_client.get("/api/bookings/FB-NOPE00")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
