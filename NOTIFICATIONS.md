# Mendyr notifications

The API persists notifications in the booking, support or verification transaction. A signed-in user reads their own inbox at GET /api/v1/notifications. The existing read and read-all routes synchronize state across clients on refresh. Firebase is optional for inbox access.

| Event | Recipients and destination |
|---|---|
| New booking | Patient booking and up to 20 nearest eligible active professionals, linked to open requests. The request list and accept endpoint remain authoritative. |
| Assignment, release, expiry and visit progress | Patient booking, using the existing lifecycle handlers |
| Cancellation | Patient and assigned professional. Staff cancellations retain the existing support message. |
| Upcoming visit | Patient and assigned professional. Beat checks every 15 minutes for visits starting within 30 minutes. A booking attribute records the scheduled time and assignee to avoid repeat reminders. |
| Professional document submission | Active admins and super admins, linked to verification |
| Verification decision or document rejection | Professional inbox |
| Support ticket and follow-up | Active admins and super admins receive the ticket reference. A staff reply alerts the ticket owner. This does not add a ticket management UI. |

## Staging setup

1. Use an isolated database, Redis broker and Firebase project. Install the locked backend dependencies with `uv sync --frozen`. This uses existing tables. Deploy the updated API, worker and scheduler together.
2. Enable Firebase Cloud Messaging HTTP v1. Set FCM_PROJECT_ID and FCM_CREDENTIALS_JSON in worker secrets. The latter is the service account JSON content, with permission to send messages. Never put it in a client, build artifact or repository.
3. Set CELERY_BROKER_URL and CELERY_RESULT_BACKEND. Run `uv run celery -A app.workers.celery_app worker --loglevel=info` and one `uv run celery -A app.workers.celery_app beat --loglevel=info`. Review existing scheduled jobs, including weekly payouts, before starting Beat. Without these processes, inbox writes still work but scheduled delivery and reminders do not.
4. Register Android package com.taindua.mendyrmobile in the same Firebase project. Provide google-services.json as an EAS file variable GOOGLE_SERVICES_JSON, whose value at build time is a path. Set the staging API URL in the selected EAS profile. All current profiles otherwise share a host. Rebuild a native preview APK with `eas build --platform android --profile preview`. Expo Go cannot verify remote delivery.
5. Use the bell in the patient or professional header and choose Enable alerts. The native Android token is registered with POST /api/v1/users/me/devices. Rotation and app resume renew registration. Logout attempts to unregister the token. Disable alerts in Android settings. Offline logout can leave an active registration until the next successful sync.
6. Point the website BACKEND_URL and portal NEXT_PUBLIC_API_BASE_URL at staging. Browser clients use visible-page polling. Closing the browser stops alerts. Android shows the latest 100 items and the portal shows 30. Mark all covers the entire inbox.

## Verification and operations

- Use synthetic accounts. Check that only suitable professionals receive an offer, a second account cannot mark another user's message as read, and read state refreshes on both clients. Run tests/integration/test_booking_flow.py only on a disposable local PostGIS database. The test fixture drops tables.
- Check Android foreground, locked, terminated, permission denied, token rotation and switching accounts. Push text is generic. A tap should open the current authenticated inbox. Check duplicate reminders, staff cancellations, support and document review.
- Beat polls every five seconds. Workers lock queued rows individually, skip read or expired events after 15 minutes and retire unregistered tokens. Transient transport errors receive two short retries. Delivery is best effort. A crash after provider acceptance can repeat delivery. SENT means FCM accepted at least one device, not that a user saw the alert.
- Monitor queue age, failed deliveries, worker exceptions and invalid registrations. Missing credentials leave rows queued. To pause remote delivery, remove the drain schedule and restart Beat. Inbox messages remain available. No SMS, email or closed-browser web push is configured.
