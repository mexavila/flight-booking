"""Integration: occupancy events are coalesced and always end with the correct state."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

import fakeredis

from app.application.occupancy_publisher import OccupancyPublisher
from app.infrastructure.redis_broker import RedisEventBroker, flight_channel
from app.infrastructure.redis_lock_store import RedisSeatLockStore

FLIGHT = "f-occ"


def _booked(seats: list[str]):
    async def _provider(_fid: str) -> list[str]:
        return seats

    return _provider


class Collector:
    """Subscribes and drains messages in the background (robust on fakeredis)."""

    def __init__(self, fake) -> None:
        self._fake = fake
        self.messages: list[dict] = []
        self._pubsub = None
        self._task: asyncio.Task[None] | None = None

    async def start(self, channel: str) -> None:
        self._pubsub = self._fake.pubsub()
        await self._pubsub.subscribe(channel)
        self._task = asyncio.create_task(self._run())
        await asyncio.sleep(0.01)

    async def _run(self) -> None:
        assert self._pubsub is not None
        async for item in self._pubsub.listen():
            if item["type"] == "message":
                self.messages.append(json.loads(item["data"]))

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._pubsub:
            await self._pubsub.aclose()


async def _make():
    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    store = RedisSeatLockStore(fake, max_seats_per_session=4)
    broker = RedisEventBroker(fake)

    async def _total(_fid: str) -> int:
        return 20

    pub = OccupancyPublisher(store, broker, _booked([]), _total, coalesce_ms=50)
    return fake, store, pub


async def test_burst_of_events_coalesces_into_one_message() -> None:
    fake, store, pub = await _make()
    collector = Collector(fake)
    await collector.start(flight_channel(FLIGHT))

    now = int(datetime.now(UTC).timestamp() * 1000)
    for i in range(20):
        # Distinct seats: row 1..4, columns A..E (20 unique seats).
        seat = f"{i // 5 + 1}{chr(65 + i % 5)}"
        await store.lock(FLIGHT, seat, f"sess-{i}", 60_000, now)
        pub.schedule(FLIGHT)
    await pub.drain()
    await asyncio.sleep(0.05)

    await collector.stop()
    await fake.aclose()
    # A burst collapses to a small number of messages (not one per event), and the
    # final message always carries the latest state.
    assert 1 <= len(collector.messages) <= 5
    assert all(m["type"] == "flight.occupancy" for m in collector.messages)
    last = collector.messages[-1]["payload"]
    assert last["total"] == 20
    assert last["locked"] == len(await store.active_locks(FLIGHT, now))


async def test_last_message_reflects_final_state() -> None:
    fake, store, pub = await _make()
    collector = Collector(fake)
    await collector.start(flight_channel(FLIGHT))

    now = int(datetime.now(UTC).timestamp() * 1000)
    await store.lock(FLIGHT, "1A", "s", 60_000, now)
    pub.schedule(FLIGHT)
    await store.lock(FLIGHT, "1B", "s2", 60_000, now)  # inside the window
    await pub.drain()
    await asyncio.sleep(0.05)

    await collector.stop()
    await fake.aclose()
    assert len(collector.messages) == 1
    assert collector.messages[0]["payload"]["locked"] == 2


async def test_sequential_windows_emit_one_each() -> None:
    fake, _store, pub = await _make()
    collector = Collector(fake)
    await collector.start(flight_channel(FLIGHT))

    pub.schedule(FLIGHT)
    await pub.drain()
    pub.schedule(FLIGHT)
    await pub.drain()
    await asyncio.sleep(0.05)

    await collector.stop()
    await fake.aclose()
    assert len(collector.messages) == 2
    assert all(m["type"] == "flight.occupancy" for m in collector.messages)


async def test_lock_seat_schedules_occupancy_notification() -> None:
    """LockSeat must ask the coalescing publisher for a flight.occupancy broadcast."""
    from datetime import UTC, datetime

    from app.application.lock_seat import LockSeat
    from app.domain.flights import Flight, FlightStatus
    from app.infrastructure.redis_broker import RedisEventBroker

    class Repo:
        async def get(self, _id: str) -> Flight:
            return Flight(
                id="f1",
                origin="BOG",
                destination="MDE",
                departure_at=datetime(2030, 1, 3, tzinfo=UTC),
                price=100,
                status=FlightStatus.SCHEDULED,
                seat_rows=2,
                seat_cols="AB",
            )

        async def search(self, *_a: object) -> list[Flight]:
            return []

        async def update_status(self, *_a: object) -> None:
            return None

    class Notifier:
        def __init__(self) -> None:
            self.flights: list[str] = []

        def schedule(self, flight_id: str) -> None:
            self.flights.append(flight_id)

    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    store = RedisSeatLockStore(fake, max_seats_per_session=4)
    notifier = Notifier()
    use_case = LockSeat(Repo(), store, RedisEventBroker(fake), occupancy=notifier)  # type: ignore[arg-type]
    await use_case.execute("f1", "1A", "me")
    await fake.aclose()
    assert notifier.flights == ["f1"]
