"""Delivery checks using synthetic devices and an in-memory HTTP transport."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpx
import pytest

from app.core.constants import NotificationStatus
from app.integrations.push import fcm
from app.services.notification_service import NotificationService
from app.workers.tasks.notifications import deliver


@pytest.mark.asyncio
async def test_inbox_is_written_without_network():
    session = Mock(flush=AsyncMock())
    await NotificationService(session).push_to_user(
        uuid.uuid4(), title="Visit", body="Private details", data={"template_key": "visit"}
    )
    row = session.add.call_args.args[0]
    assert row.status == NotificationStatus.QUEUED
    assert row.template_key == "visit"
    assert row.body == "Private details"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,expected", [(200, "sent"), (404, "unregistered"), (503, "retry"), (403, "failed")]
)
async def test_fcm_envelope(status, expected):
    def respond(request):
        assert request.headers["authorization"] == "Bearer test"
        message = json.loads(request.content)["message"]
        assert message["data"] == {"inbox": "true"}
        assert message["notification"] == {
            "title": "Mendyr",
            "body": "You have a new update. Open your inbox.",
        }
        return httpx.Response(status, json={"error": {"details": [{"errorCode": "UNREGISTERED"}]}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with patch.object(fcm, "access_token", return_value="test"):
            assert await fcm.send(client, "device", "event") == expected


@pytest.mark.asyncio
async def test_partial_delivery_and_retired_device():
    devices = [SimpleNamespace(push_token=t, is_active=True) for t in ("old", "current")]
    session = AsyncMock()
    session.scalars.return_value = devices
    row = SimpleNamespace(
        id=uuid.uuid4(), user_id=uuid.uuid4(), created_at=datetime.now(UTC), read_at=None
    )
    with (
        patch.object(fcm, "send", side_effect=["unregistered", "retry", "sent"]),
        patch("asyncio.sleep", new_callable=AsyncMock),
    ):
        await deliver(session, None, row)
    assert row.status == NotificationStatus.SENT
    assert not devices[0].is_active and devices[1].is_active


@pytest.mark.asyncio
@pytest.mark.parametrize("read,age", [(True, 0), (False, 16)])
async def test_skip_read_and_stale(read, age):
    now = datetime.now(UTC)
    row = SimpleNamespace(created_at=now - timedelta(minutes=age), read_at=now if read else None)
    session = AsyncMock()
    await deliver(session, None, row)
    session.scalars.assert_not_awaited()
    assert row.status == NotificationStatus.FAILED
