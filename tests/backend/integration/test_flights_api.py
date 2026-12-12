from datetime import UTC, date, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.time import bogota_day_range, to_bogota
from app.infrastructure.models import FlightModel
from app.infrastructure.seed import seed_flights


async def _seed(db_session: AsyncSession) -> None:
    await seed_flights(db_session)


async def test_search_returns_all_seeded_flights(api_client: AsyncClient, db_session: AsyncSession) -> None:
    await _seed(db_session)
    response = await api_client.get("/api/flights")
    assert response.status_code == 200
    body = response.json()
    assert len(body) > 0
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
    target_day = to_bogota(datetime.fromisoformat(all_flights[0]["departure_at"])).date().isoformat()
    response = await api_client.get("/api/flights", params={"date": target_day})
    assert response.status_code == 200
    assert all(
        to_bogota(datetime.fromisoformat(f["departure_at"])).date().isoformat() == target_day
        for f in response.json()
    )


async def test_search_date_uses_bogota_day_boundaries(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    day = date(2026, 12, 12)
    start, end = bogota_day_range(day)
    departures = [
        ("before", start.replace(microsecond=0) - datetime.resolution),
        ("start", start),
        ("inside", end - datetime.resolution),
        ("end", end),
    ]
    for flight_id, departure_at in departures:
        db_session.add(
            FlightModel(
                id=flight_id,
                origin="BOG",
                destination="MDE",
                departure_at=departure_at,
                price=100,
                status="SCHEDULED",
                seat_rows=1,
                seat_cols="A",
            )
        )
    await db_session.commit()

    response = await api_client.get("/api/flights", params={"date": day.isoformat()})

    assert response.status_code == 200
    assert {flight["id"] for flight in response.json()} == {"start", "inside"}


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


async def test_get_departed_flight_returns_departed_status(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(
        FlightModel(
            id="departed-flight",
            origin="BOG",
            destination="MDE",
            departure_at=datetime.now(UTC) - timedelta(minutes=1),
            price=100,
            status="DEPARTED",
            seat_rows=1,
            seat_cols="A",
        )
    )
    await db_session.commit()

    response = await api_client.get("/api/flights/departed-flight")

    assert response.status_code == 200
    assert response.json()["status"] == "DEPARTED"
