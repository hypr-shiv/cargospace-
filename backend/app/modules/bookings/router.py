import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.modules.bookings.schemas import BookingRead, HoldCreateRequest
from app.modules.bookings.service import (
    cancel_booking_hold,
    create_capacity_hold,
    get_authorized_booking,
    list_user_bookings,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/bookings", tags=["Bookings & Holds"])


@router.post("/holds", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
async def create_hold(
    payload: HoldCreateRequest,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> BookingRead:
    booking = await create_capacity_hold(db, user.id, payload, idempotency_key)
    return BookingRead.model_validate(booking)


@router.get("", response_model=list[BookingRead])
async def list_bookings(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[BookingRead]:
    items = await list_user_bookings(db, user.id, user.role)
    return [BookingRead.model_validate(b) for b in items]


@router.get("/{booking_id}", response_model=BookingRead)
async def get_booking(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BookingRead:
    booking = await get_authorized_booking(db, user.id, user.role, booking_id)
    return BookingRead.model_validate(booking)


@router.post("/{booking_id}/cancel", response_model=BookingRead)
async def cancel_booking(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BookingRead:
    booking = await cancel_booking_hold(db, user.id, user.role, booking_id)
    return BookingRead.model_validate(booking)
