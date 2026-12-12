"""P7.4 — admin REST endpoints: contract, validation, errors and emitted events."""

from __future__ import annotations

import json

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.seed import seed_flights

ADMIN = {"X-Admin-Token": "admin-dev-token"}


async def _flight(api_client: AsyncClient, db_session: AsyncSession) -> dict:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    return next(f for f in flights if len(f["seat_cols"]) >= 5 and f["seat_rows"] >= 3)


async def _occupancy(api_client: AsyncClient, fid: str) -> dict:
    return (await api_client.get(f"/api/flights/{fid}/occupancy")).json()


async def test_book_selected_seats(api_client: AsyncClient, db_session: AsyncSession) -> None:
    flight = await _flight(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/book",
        json={"seats": ["1A", "1B"]},
        headers=ADMIN,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["applied"] == ["1A", "1B"]
    assert body["skipped"] == []
    assert body["booking_code"].startswith("FB-")
    seats = (await api_client.get(f"/api/flights/{flight['id']}/seats")).json()
    state = {s["seat"]: s["state"] for s in seats["seats"]}
    assert state["1A"] == "BOOKED" and state["1B"] == "BOOKED"


async def test_book_skips_booked_and_reports_reason(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/book",
        json={"seats": ["2A"]},
        headers=ADMIN,
    )
    response = await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/book",
        json={"seats": ["2A", "2B"]},
        headers=ADMIN,
    )
    body = response.json()
    assert body["applied"] == ["2B"]
    assert body["skipped"] == [{"seat": "2A", "reason": "SEAT_BOOKED"}]


async def test_lock_selected_seats_and_occupancy(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/lock",
        json={"seats": ["3A"], "ttl_seconds": 60},
        headers=ADMIN,
    )
    assert response.status_code == 200
    assert response.json()["applied"] == ["3A"]
    assert (await _occupancy(api_client, flight["id"]))["locked"] == 1


async def test_lock_count_random_selector(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/lock",
        json={"count": 5, "pick": "random", "ttl_seconds": 60},
        headers=ADMIN,
    )
    assert response.status_code == 200
    assert len(response.json()["applied"]) == 5


async def test_book_all_marks_flight_sold_out(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    small = next(
        f
        for f in flights
        if not f["id"].startswith("DEMO-")
        and f["seat_rows"] * len(f["seat_cols"]) <= 80
    )
    response = await api_client.post(
        f"/api/admin/flights/{small['id']}/seats/book", json={"all": True}, headers=ADMIN
    )
    assert response.status_code == 200
    assert len(response.json()["applied"]) == small["seat_rows"] * len(small["seat_cols"])
    detail = (await api_client.get(f"/api/flights/{small['id']}")).json()
    assert detail["status"] == "SOLD_OUT"


async def test_release_locks(api_client: AsyncClient, db_session: AsyncSession) -> None:
    flight = await _flight(api_client, db_session)
    await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/lock",
        json={"seats": ["1A", "1B"], "ttl_seconds": 60},
        headers=ADMIN,
    )
    response = await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/release", json={"all": True}, headers=ADMIN
    )
    assert response.status_code == 200
    assert sorted(response.json()["released"]) == ["1A", "1B"]
    assert (await _occupancy(api_client, flight["id"]))["locked"] == 0


async def test_reset_clears_everything_and_restores_status(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_flights(db_session)
    flights = (await api_client.get("/api/flights")).json()
    small = next(
        f
        for f in flights
        if not f["id"].startswith("DEMO-")
        and f["seat_rows"] * len(f["seat_cols"]) <= 80
    )
    fid = small["id"]
    await api_client.post(f"/api/admin/flights/{fid}/seats/book", json={"all": True}, headers=ADMIN)
    assert (await api_client.get(f"/api/flights/{fid}")).json()["status"] == "SOLD_OUT"

    response = await api_client.post(f"/api/admin/flights/{fid}/reset", headers=ADMIN)
    assert response.status_code == 200
    body = response.json()
    assert body["cleared_bookings"] >= 1

    detail = (await api_client.get(f"/api/flights/{fid}")).json()
    assert detail["status"] == "SCHEDULED"
    occupancy = await _occupancy(api_client, fid)
    assert occupancy["booked"] == 0 and occupancy["available"] == occupancy["total"]


@pytest.mark.parametrize(
    "body",
    [
        {"seats": ["1A"], "count": 2},
        {"count": 2, "all": True},
        {},
        {"seats": ["1A"], "all": True},
    ],
)
async def test_selector_requires_exactly_one_mode(
    api_client: AsyncClient, db_session: AsyncSession, body: dict
) -> None:
    flight = await _flight(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/book", json=body, headers=ADMIN
    )
    assert response.status_code == 422


async def test_lock_rejects_ttl_out_of_range(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    response = await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/lock",
        json={"seats": ["1A"], "ttl_seconds": 99999},
        headers=ADMIN,
    )
    assert response.status_code == 422


async def test_admin_endpoints_require_token(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    flight = await _flight(api_client, db_session)
    for path, body in [
        ("seats/book", {"seats": ["1A"]}),
        ("seats/lock", {"seats": ["1A"]}),
        ("seats/release", {"all": True}),
    ]:
        response = await api_client.post(f"/api/admin/flights/{flight['id']}/{path}", json=body)
        assert response.status_code == 401
    assert (await api_client.post(f"/api/admin/flights/{flight['id']}/reset")).status_code == 401


async def test_unknown_flight_is_404_for_admin_actions(api_client: AsyncClient) -> None:
    for path, body in [
        ("seats/book", {"seats": ["1A"]}),
        ("seats/lock", {"seats": ["1A"]}),
        ("seats/release", {"all": True}),
    ]:
        response = await api_client.post(f"/api/admin/flights/nope/{path}", json=body, headers=ADMIN)
        assert response.status_code == 404


async def test_events_are_published_with_increasing_seq(
    api_client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every applied seat emits one event; `seq` strictly increases per flight."""
    captured: list[dict[str, object]] = []

    from app.infrastructure import redis_broker

    original = redis_broker.RedisEventBroker.publish

    async def spy(self, flight_id, event_type, payload):  # type: ignore[no-untyped-def]
        envelope = await original(self, flight_id, event_type, payload)
        captured.append(envelope)
        return envelope

    monkeypatch.setattr(redis_broker.RedisEventBroker, "publish", spy)

    flight = await _flight(api_client, db_session)
    await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/book",
        json={"seats": ["1A", "1B", "1C"]},
        headers=ADMIN,
    )
    seat_events = [e for e in captured if e["type"] == "seat.booked"]
    assert len(seat_events) == 3
    seqs = [int(e["seq"]) for e in seat_events]  # type: ignore[arg-type]
    assert seqs == sorted(seqs) and len(set(seqs)) == 3
    assert all(e["flight_id"] == flight["id"] for e in seat_events)
    assert json.dumps(seat_events)
