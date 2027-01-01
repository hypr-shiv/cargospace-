import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.integrations.base import NotificationSender
from app.integrations.factory import get_notification_sender
from app.modules.bookings.service import get_participant_booking
from app.modules.communications.schemas import MessageCreateRequest, MessageRead
from app.modules.communications.service import (
    list_booking_messages,
    post_booking_message,
    stream_booking_messages,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/bookings", tags=["Booking Chat & SSE"])


@router.get("/{booking_id}/messages", response_model=list[MessageRead])
async def get_messages(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[MessageRead]:
    return await list_booking_messages(db, user, booking_id)


@router.post(
    "/{booking_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    booking_id: uuid.UUID,
    payload: MessageCreateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    notifications: Annotated[NotificationSender, Depends(get_notification_sender)],
) -> MessageRead:
    return await post_booking_message(db, user, booking_id, payload, notifications)


@router.get("/{booking_id}/messages/stream")
async def stream_messages(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    once: Annotated[bool, Query()] = False,
) -> StreamingResponse:
    await get_participant_booking(
        db, user.id, user.role, booking_id, allow_driver=True
    )
    return StreamingResponse(
        stream_booking_messages(booking_id, max_events=0 if once else None),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
