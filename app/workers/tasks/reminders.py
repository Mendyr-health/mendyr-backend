"""Push reminders for upcoming visits — runs every 15 minutes via Celery beat."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.constants import BookingStatus
from app.models.booking import Booking
from app.models.professional import ProfessionalProfile
from app.services.notification_service import NotificationService
from app.workers.celery_app import celery_app
from app.workers.tasks._runner import run_with_session

REMINDER_WINDOW_MINUTES = 30


@celery_app.task(name="app.workers.tasks.reminders.send_upcoming_visit_reminders")
def send_upcoming_visit_reminders() -> int:
    async def _run(session):
        now = datetime.now(UTC)
        window_end = now + timedelta(minutes=REMINDER_WINDOW_MINUTES)
        result = await session.execute(
            select(Booking)
            .where(
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.ASSIGNED]),
                Booking.scheduled_start_at >= now,
                Booking.scheduled_start_at <= window_end,
            )
            .with_for_update(skip_locked=True)
        )
        notifications = NotificationService(session)
        sent = 0
        for booking in result.scalars():
            attrs = booking.extended_attributes or {}
            reminder = f"{booking.scheduled_start_at.isoformat()}:{booking.professional_id}"
            if attrs.get("reminder_for") == reminder:
                continue
            booking.extended_attributes = {**attrs, "reminder_for": reminder}
            recipients = [booking.patient_id]
            if booking.professional_id:
                pro = await session.get(ProfessionalProfile, booking.professional_id)
                if pro:
                    recipients.append(pro.user_id)
            for user_id in recipients:
                await notifications.push_to_user(
                    user_id,
                    title="Upcoming visit",
                    body="Your scheduled visit starts soon.",
                    data={"template_key": "visit_reminder", "booking_id": str(booking.id)},
                )
            sent += 1
        return sent

    return run_with_session(_run)
