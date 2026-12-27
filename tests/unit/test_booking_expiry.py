"""Check the per-process expiry throttle independently of the runner's uptime."""

from unittest.mock import AsyncMock, Mock

from app.services import booking_service


async def test_first_sweep_runs_at_zero_and_throttles_subsequent_requests(monkeypatch):
    clock = Mock()
    monkeypatch.setattr(booking_service, "time", clock)
    monkeypatch.setattr(booking_service, "_last_stale_sweep", None)
    service = booking_service.BookingService(Mock())
    query = AsyncMock(return_value=[])
    service.bookings.list_stale_searching = query

    clock.monotonic.return_value = 0.0
    await service.expire_stale_requests()
    query.assert_awaited_once()

    clock.monotonic.return_value = booking_service.STALE_SWEEP_INTERVAL_SECONDS - 1
    await service.expire_stale_requests()
    query.assert_awaited_once()

    clock.monotonic.return_value = booking_service.STALE_SWEEP_INTERVAL_SECONDS
    await service.expire_stale_requests()
    assert query.await_count == 2
