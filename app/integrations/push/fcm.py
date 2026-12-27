"""FCM v1. Keep private details in the authenticated inbox only."""

import asyncio
import json
from functools import lru_cache

import httpx
from google.auth.transport.requests import Request
from google.oauth2.service_account import Credentials

from app.core.config import settings


@lru_cache(maxsize=1)
def credentials() -> Credentials:
    return Credentials.from_service_account_info(
        json.loads(settings.FCM_CREDENTIALS_JSON),
        scopes=["https://www.googleapis.com/auth/firebase.messaging"],
    )


def access_token() -> str:
    creds = credentials()
    if not creds.valid:
        creds.refresh(Request())
    return creds.token


async def send(client: httpx.AsyncClient, token: str, event_id: str) -> str:
    response = await client.post(
        f"https://fcm.googleapis.com/v1/projects/{settings.FCM_PROJECT_ID}/messages:send",
        headers={"Authorization": f"Bearer {await asyncio.to_thread(access_token)}"},
        json={
            "message": {
                "token": token,
                "notification": {
                    "title": "Mendyr",
                    "body": "You have a new update. Open your inbox.",
                },
                "android": {
                    "ttl": "300s",
                    "notification": {"channel_id": "updates", "tag": event_id},
                },
                "data": {"inbox": "true"},
            }
        },
    )
    if response.is_success:
        return "sent"
    if response.status_code == 404 and any(
        item.get("errorCode") == "UNREGISTERED"
        for item in response.json().get("error", {}).get("details", [])
    ):
        return "unregistered"
    if response.status_code == 429 or response.status_code >= 500:
        return "retry"
    return "failed"
