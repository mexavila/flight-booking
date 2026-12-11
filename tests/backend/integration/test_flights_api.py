from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.seed import seed_flights


async def _seed(db_session: AsyncSession) -> None:
    await seed_flights(db_session)


async def test_search_returns_all_seeded_flights(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await _seed(db_session)
    response = await api_client.get("/api/flights")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 12
    assert {"id", "origin", "destination", "price", "status"} <= set(body[0])


async def test_search_filters_by_origin_and_destination(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    await _seed(db_session)
    response = await api_client.get("/api/flights", params={"origin": "BOG", "destination": "MDE"})
    assert response.status_code == 200
    body = response.json()
    assert len(body) >= 1
    assert all(f["origin"] == "BOG" and f["destination"] == "MDE" for f in body)


async def test_search_filters_by_date(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await _seed(db_session)
    all_flights = (await api_client.get("/api/flights")).json()
    target_day = all_flights[0]["departure_at"][:10]
    response = await api_client.get("/api/flights", params={"date": target_day})
    assert response.status_code == 200
    assert all(f["departure_at"][:10] == target_day for f in response.json())


async def test_search_invalid_origin_length_is_422(api_client: AsyncClient) -> None:
    response = await api_client.get("/api/flights", params={"origin": "BO"})
    assert response.status_code == 422


async def test_get_flight_returns_detail(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await _seed(db_session)
    first = (await api_client.get("/api/flights")).json()[0]
    response = await api_client.get(f"/api/flights/{first['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == first["id"]


async def test_get_flight_missing_is_404(api_client: AsyncClient) -> None:
    response = await api_client.get("/api/flights/does-not-exist")
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
