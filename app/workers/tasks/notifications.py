"""Async/retriable notification dispatch — offloads slow push/SMS sends off the request path."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.core.constants import DevicePlatform, NotificationChannel, NotificationStatus, UserStatus
from app.integrations.push import fcm
from app.models.notification import Notification
from app.models.user import DeviceToken, User
from app.services.notification_service import NotificationService
from app.workers.celery_app import celery_app
from app.workers.tasks._runner import run_with_session


@celery_app.task(name="app.workers.tasks.notifications.send_push", bind=True, max_retries=3)
def send_push(self, user_id: str, title: str, body: str, data: dict | None = None) -> None:
    async def _run(session):
        await NotificationService(session).push_to_user(
            uuid.UUID(user_id), title=title, body=body, data=data
        )

    try:
        run_with_session(_run)
    except Exception as exc:  # noqa: BLE001 — retry on any transient failure (network, DB)
        raise self.retry(exc=exc, countdown=2**self.request.retries) from exc


@celery_app.task(name="app.workers.tasks.notifications.drain", expires=10)
def drain() -> int:
    """Claim committed rows only. Each event commits independently."""
    if not settings.FCM_PROJECT_ID or not settings.FCM_CREDENTIALS_JSON:
        return 0

    async def _run(session):
        count = 0
        async with httpx.AsyncClient(timeout=8) as client:
            for _ in range(30):
                row = await session.scalar(
                    select(Notification)
                    .where(
                        Notification.channel == NotificationChannel.PUSH,
                        Notification.status == NotificationStatus.QUEUED,
                    )
                    .order_by(Notification.created_at)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
                if row is None:
                    break
                await deliver(session, client, row)
                await session.commit()
                count += 1
        return count

    return run_with_session(_run)


async def deliver(session, client, row):
    now = datetime.now(UTC)
    row.status = NotificationStatus.FAILED
    if row.read_at or now - row.created_at.replace(tzinfo=UTC) > timedelta(minutes=15):
        row.failure_reason = "Already read or expired"
        return
    devices = await session.scalars(
        select(DeviceToken)
        .join(User)
        .where(
            DeviceToken.user_id == row.user_id,
            User.status == UserStatus.ACTIVE,
            DeviceToken.platform == DevicePlatform.ANDROID,
            DeviceToken.is_active.is_(True),
        )
    )
    row.failure_reason = "No registered Android device"
    for device in devices:
        for delay in (0, 1, 3):
            if delay:
                await asyncio.sleep(delay)
            try:
                result = await fcm.send(client, device.push_token, str(row.id))
            except httpx.TransportError:
                result = "retry"
            if result != "retry":
                break
        if result == "unregistered":
            device.is_active = False
        if result == "sent":
            row.status = NotificationStatus.SENT
            row.sent_at = datetime.now(UTC)
            row.failure_reason = None
        elif row.status != NotificationStatus.SENT:
            row.failure_reason = "FCM delivery failed"
