"""Persist inbox events within the business transaction. Workers deliver committed pushes."""

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import ADMIN_ROLES, NotificationChannel, NotificationStatus, UserStatus
from app.models.booking import Booking
from app.models.notification import Notification
from app.models.professional import ProfessionalProfile
from app.models.user import User


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def push_to_user(
        self, user_id: uuid.UUID, *, title: str, body: str, data: dict | None = None
    ) -> None:
        notification = Notification(
            user_id=user_id,
            channel=NotificationChannel.PUSH,
            template_key=data.get("template_key", "generic") if data else "generic",
            title=title,
            body=body,
            data=json.dumps(data) if data else None,
            status=NotificationStatus.QUEUED,
            created_at=datetime.now(UTC),
        )
        self.session.add(notification)
        await self.session.flush()

    async def notify_admins(self, *, title: str, body: str, key: str) -> None:
        ids = await self.session.scalars(
            select(User.id).where(User.role.in_(ADMIN_ROLES), User.status == UserStatus.ACTIVE)
        )
        for user_id in ids:
            await self.push_to_user(user_id, title=title, body=body, data={"template_key": key})

    async def notify_new_offer(self, *, professional_id: uuid.UUID, booking: Booking) -> None:
        professional = await self.session.get(ProfessionalProfile, professional_id)
        if professional is None:
            return
        await self.push_to_user(
            professional.user_id,
            title="New booking request",
            body=f"{booking.service_name_snapshot} near you — open the app to accept.",
            data={"template_key": "offer_received", "booking_id": str(booking.id)},
        )

    async def notify_offer_accepted(self, booking: Booking) -> None:
        await self.push_to_user(
            booking.patient_id,
            title="Professional assigned!",
            body=f"Your {booking.service_name_snapshot} booking has been confirmed.",
            data={"template_key": "booking_confirmed", "booking_id": str(booking.id)},
        )

    async def notify_booking_status(self, booking: Booking, *, title: str, body: str) -> None:
        await self.push_to_user(
            booking.patient_id,
            title=title,
            body=body,
            data={
                "template_key": "booking_status",
                "booking_id": str(booking.id),
                "status": booking.status.value,
            },
        )
