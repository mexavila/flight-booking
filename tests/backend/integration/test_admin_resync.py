"""P7.5 — backend emits `flight.resync` and `seat.released {reason:"forced"}`."""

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
    return next(f for f in flights if len(f["seat_cols"]) >= 5)


@pytest.fixture()
def captured_events(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    from app.infrastructure import redis_broker

    events: list[dict] = []
    original = redis_broker.RedisEventBroker.publish

    async def spy(self, flight_id, event_type, payload):  # type: ignore[no-untyped-def]
        envelope = await original(self, flight_id, event_type, payload)
        events.append(envelope)
        return envelope

    monkeypatch.setattr(redis_broker.RedisEventBroker, "publish", spy)
    return events


async def test_reset_emits_flight_resync_with_reason_reset(
    api_client: AsyncClient, db_session: AsyncSession, captured_events: list[dict]
) -> None:
    flight = await _flight(api_client, db_session)
    await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/book", json={"seats": ["1A"]}, headers=ADMIN
    )
    await api_client.post(f"/api/admin/flights/{flight['id']}/reset", headers=ADMIN)

    resync = [e for e in captured_events if e["type"] == "flight.resync"]
    assert len(resync) == 1
    assert resync[0]["payload"] == {"reason": "reset"}
    assert resync[0]["flight_id"] == flight["id"]
    # And the occupancy event follows so counters refresh immediately.
    assert any(e["type"] == "flight.occupancy" for e in captured_events)


async def test_admin_release_emits_forced_reason(
    api_client: AsyncClient, db_session: AsyncSession, captured_events: list[dict]
) -> None:
    flight = await _flight(api_client, db_session)
    await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/lock",
        json={"seats": ["1A", "1B"], "ttl_seconds": 60},
        headers=ADMIN,
    )
    captured_events.clear()
    await api_client.post(
        f"/api/admin/flights/{flight['id']}/seats/release", json={"all": True}, headers=ADMIN
    )
    released = [e for e in captured_events if e["type"] == "seat.released"]
    assert len(released) == 2
    assert all(e["payload"]["reason"] == "forced" for e in released)
    assert json.dumps(released)


async def test_user_release_still_reports_manual(
    api_client: AsyncClient, db_session: AsyncSession, captured_events: list[dict]
) -> None:
    """The user flow keeps `manual`; only the admin release is `forced`."""
    flight = await _flight(api_client, db_session)
    headers = {"X-Session-Id": "sess-a"}
    await api_client.post(f"/api/flights/{flight['id']}/seats/1A/lock", headers=headers)
    captured_events.clear()
    await api_client.delete(f"/api/flights/{flight['id']}/seats/1A/lock", headers=headers)
    released = [e for e in captured_events if e["type"] == "seat.released"]
    assert released and released[0]["payload"]["reason"] == "manual"
