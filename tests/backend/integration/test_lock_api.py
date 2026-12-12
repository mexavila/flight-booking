"""Integration: lock/release endpoints, every error and the happy path."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.seed import seed_flights

HEADERS_A = {"X-Session-Id": "sess-a"}
HEADERS_B = {"X-Session-Id": "sess-b"}


async def _flight_id(api_client: AsyncClient, db_session: AsyncSession) -> str:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    return next(f["id"] for f in flights if not f["id"].startswith("DEMO-"))


async def test_lock_happy_path(api_client: AsyncClient, db_session: AsyncSession) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_A)
    assert response.status_code == 200
    assert response.json()["expires_at_ms"] > 0
    seats = (await api_client.get(f"/api/flights/{fid}/seats", headers=HEADERS_A)).json()
    seat = next(s for s in seats["seats"] if s["seat"] == "1A")
    assert seat["state"] == "LOCKED" and seat["mine"] is True


async def test_lock_other_session_is_409(api_client: AsyncClient, db_session: AsyncSession) -> None:
    fid = await _flight_id(api_client, db_session)
    await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_A)
    response = await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_B)
    assert response.status_code == 409
    assert response.json()["code"] == "SEAT_LOCKED"


async def test_lock_invalid_seat_is_422(api_client: AsyncClient, db_session: AsyncSession) -> None:
    fid = await _flight_id(api_client, db_session)
    response = await api_client.post(f"/api/flights/{fid}/seats/99Z/lock", headers=HEADERS_A)
    assert response.status_code == 422
    assert response.json()["code"] == "SEAT_INVALID"


async def test_lock_max_seats_is_422(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    # Pick a flight whose layout has at least 5 seats in the first row, and derive the
    # seat ids from its real columns instead of assuming a fixed layout.
    flight = next(f for f in flights if len(f["seat_cols"]) >= 5)
    seats = [f"1{c}" for c in flight["seat_cols"][:5]]
    for seat in seats[:4]:
        assert (
            await api_client.post(
                f"/api/flights/{flight['id']}/seats/{seat}/lock", headers=HEADERS_A
            )
        ).status_code == 200
    response = await api_client.post(
        f"/api/flights/{flight['id']}/seats/{seats[4]}/lock", headers=HEADERS_A
    )
    assert response.status_code == 422
    assert response.json()["code"] == "MAX_SEATS"


async def test_lock_cancelled_flight_is_409(api_client: AsyncClient, db_session: AsyncSession) -> None:
    fid = await _flight_id(api_client, db_session)
    await api_client.patch(
        f"/api/admin/flights/{fid}/status",
        json={"status": "CANCELLED"},
        headers={"X-Admin-Token": "admin-dev-token"},
    )
    response = await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_A)
    assert response.status_code == 409
    assert response.json()["code"] == "FLIGHT_NOT_BOOKABLE"


async def test_release_owner_204(api_client: AsyncClient, db_session: AsyncSession) -> None:
    fid = await _flight_id(api_client, db_session)
    await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_A)
    response = await api_client.delete(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_A)
    assert response.status_code == 204
    seats = (await api_client.get(f"/api/flights/{fid}/seats", headers=HEADERS_A)).json()
    assert next(s for s in seats["seats"] if s["seat"] == "1A")["state"] == "AVAILABLE"


async def test_release_non_owner_is_403(api_client: AsyncClient, db_session: AsyncSession) -> None:
    fid = await _flight_id(api_client, db_session)
    await api_client.post(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_A)
    response = await api_client.delete(f"/api/flights/{fid}/seats/1A/lock", headers=HEADERS_B)
    assert response.status_code == 403
    assert response.json()["code"] == "NOT_OWNER"


async def test_lock_unknown_flight_is_404(api_client: AsyncClient) -> None:
    response = await api_client.post("/api/flights/nope/seats/1A/lock", headers=HEADERS_A)
    assert response.status_code == 404
