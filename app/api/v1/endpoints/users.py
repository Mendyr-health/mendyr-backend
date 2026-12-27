"""Current-user profile and device-token registration."""

from fastapi import APIRouter, Depends
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.user import DeviceToken, User
from app.schemas.common import MessageResponse
from app.schemas.user import DeviceTokenIn, UserRead, UserUpdateIn
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.patch("/me", response_model=UserRead)
async def update_me(
    payload: UserUpdateIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    return await UserService(db).update_profile(current_user.id, payload)


@router.post("/me/devices", response_model=MessageResponse)
async def register_device(
    payload: DeviceTokenIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await UserService(db).register_device(current_user.id, payload)
    return MessageResponse(message="Device registered.")


@router.post("/me/devices/unregister", response_model=MessageResponse)
async def unregister_device(
    payload: DeviceTokenIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await db.execute(
        update(DeviceToken)
        .where(DeviceToken.user_id == current_user.id, DeviceToken.push_token == payload.push_token)
        .values(is_active=False)
    )
    return MessageResponse(message="Device unregistered.")
