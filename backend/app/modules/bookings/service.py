import asyncio
import secrets
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.modules.bookings.models import Booking, BookingStatus, BookingStatusHistory
from app.modules.bookings.schemas import HoldCreateRequest
from app.modules.capacity.models import (
    AllocationStatus,
    AllocationType,
    CapacityAllocation,
    CapacityFloorRect,
    CapacityListing,
    ListingStatus,
)
from app.modules.capacity.packing.floor_2d import pack_floor_2d
from app.modules.capacity.packing.schemas import (
    ExistingFloorRect,
    PackageSpec,
    VehicleBoxSpec,
)
from app.modules.cargo.service import get_owned_cargo_requirement
from app.modules.matching.service import _chargeable_price
from app.modules.providers.models import ProviderProfile

# In-process lock fallback when running on SQLite (Postgres uses SELECT ... FOR UPDATE)
_sqlite_listing_locks: dict[str, asyncio.Lock] = {}


@asynccontextmanager
async def lock_listing_context(db: AsyncSession, listing_id: uuid.UUID):
    bind = db.get_bind()
    is_sqlite = bind is not None and bind.dialect.name == "sqlite"
    if is_sqlite:
        key = str(listing_id)
        lock = _sqlite_listing_locks.setdefault(key, asyncio.Lock())
        async with lock:
            yield
    else:
        yield


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _generate_booking_code() -> str:
    return f"CS-{datetime.now(UTC).strftime('%y%m')}-{secrets.token_hex(3).upper()}"


async def load_active_floor_rects(
    db: AsyncSession,
    listing_id: uuid.UUID,
    now: datetime,
) -> list[ExistingFloorRect]:
    rows = (
        await db.execute(
            select(CapacityFloorRect, CapacityAllocation)
            .join(
                CapacityAllocation,
                CapacityFloorRect.allocation_id == CapacityAllocation.id,
            )
            .where(
                CapacityFloorRect.listing_id == listing_id,
                CapacityAllocation.status == AllocationStatus.ACTIVE.value,
            )
        )
    ).all()

    return [
        ExistingFloorRect(
            id=str(rect.id),
            allocation_id=str(alloc.id),
            allocation_type=alloc.allocation_type,
            label=rect.label,
            x_mm=rect.x_mm,
            y_mm=rect.y_mm,
            length_mm=rect.length_mm,
            width_mm=rect.width_mm,
            used_height_mm=rect.used_height_mm,
            rotated=rect.rotated,
            is_locked=rect.is_locked,
        )
        for rect, alloc in rows
        if alloc.expires_at is None or _as_utc(alloc.expires_at) > now
    ]


async def create_capacity_hold(
    db: AsyncSession,
    trader_id: uuid.UUID,
    payload: HoldCreateRequest,
    idempotency_key: str,
) -> Booking:
    if not idempotency_key.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key header is required",
        )

    existing = await db.scalar(
        select(Booking)
        .options(selectinload(Booking.history))
        .where(Booking.idempotency_key == idempotency_key)
    )
    if existing is not None:
        if existing.trader_id != trader_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Key conflict")
        return existing

    cargo = await get_owned_cargo_requirement(db, trader_id, payload.cargo_requirement_id)

    async with lock_listing_context(db, payload.listing_id):
        listing = await db.scalar(
            select(CapacityListing)
            .where(CapacityListing.id == payload.listing_id)
            .with_for_update()
        )
        if listing is None or listing.status != ListingStatus.OPEN.value:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Capacity listing is unavailable",
            )

        now = datetime.now(UTC)
        if _as_utc(listing.cut_off_at) <= now:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Booking cut-off time has passed",
            )

        if listing.allocated_weight_grams + cargo.total_weight_grams > listing.usable_weight_grams:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Insufficient weight capacity remaining",
            )

        active_rects = await load_active_floor_rects(db, listing.id, now)
        pkg_specs = [
            PackageSpec(
                sku_label=p.sku_label,
                length_mm=p.length_mm,
                width_mm=p.width_mm,
                height_mm=p.height_mm,
                weight_grams=p.weight_grams,
                quantity=p.quantity,
                is_stackable=p.is_stackable,
                can_rotate=p.can_rotate,
                max_stack_layers=p.max_stack_layers,
            )
            for p in cargo.packages
        ]
        box = VehicleBoxSpec(
            usable_length_mm=listing.usable_length_mm,
            usable_width_mm=listing.usable_width_mm,
            usable_height_mm=listing.usable_height_mm,
            door_width_mm=listing.door_width_mm,
            door_height_mm=listing.door_height_mm,
            clearance_mm=listing.clearance_mm,
            usable_weight_grams=listing.usable_weight_grams,
            allocated_weight_grams=listing.allocated_weight_grams,
        )

        outcome = pack_floor_2d(box, active_rects, pkg_specs)
        if not outcome.feasible:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=outcome.reason or "Cargo no longer fits remaining 2D truck floor",
            )

        _, chargeable_grams, total_amount_paise = _chargeable_price(
            cargo.total_weight_grams,
            cargo.total_volume_cm3,
            listing.volumetric_divisor,
            listing.price_per_kg_paise,
        )

        hold_expires = now + timedelta(minutes=settings.HOLD_TTL_MINUTES)
        booking = Booking(
            booking_code=_generate_booking_code(),
            trader_id=trader_id,
            provider_id=listing.provider_id,
            listing_id=listing.id,
            cargo_requirement_id=cargo.id,
            status=BookingStatus.RESERVED.value,
            idempotency_key=idempotency_key,
            actual_weight_grams=cargo.total_weight_grams,
            chargeable_weight_grams=chargeable_grams,
            total_amount_paise=total_amount_paise,
            hold_expires_at=hold_expires,
        )
        db.add(booking)
        await db.flush()

        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=None,
                to_status=BookingStatus.RESERVED.value,
                actor_user_id=trader_id,
                notes="10-minute capacity hold acquired",
            )
        )

        if outcome.used_repack:
            for rect_id_str, repacked in outcome.repacked_existing.items():
                rect_row = await db.get(CapacityFloorRect, uuid.UUID(rect_id_str))
                if rect_row is not None:
                    rect_row.x_mm = repacked.x_mm
                    rect_row.y_mm = repacked.y_mm
                    rect_row.length_mm = repacked.length_mm
                    rect_row.width_mm = repacked.width_mm
                    rect_row.rotated = repacked.rotated

        new_area = sum(r.length_mm * r.width_mm for r in outcome.new_rects)
        alloc = CapacityAllocation(
            listing_id=listing.id,
            booking_id=booking.id,
            allocation_type=AllocationType.HOLD.value,
            status=AllocationStatus.ACTIVE.value,
            weight_grams=cargo.total_weight_grams,
            floor_area_mm2=new_area,
            expires_at=hold_expires,
        )
        db.add(alloc)
        await db.flush()

        for rect in outcome.new_rects:
            db.add(
                CapacityFloorRect(
                    listing_id=listing.id,
                    allocation_id=alloc.id,
                    label=rect.label,
                    x_mm=rect.x_mm,
                    y_mm=rect.y_mm,
                    length_mm=rect.length_mm,
                    width_mm=rect.width_mm,
                    used_height_mm=rect.used_height_mm,
                    rotated=rect.rotated,
                    is_locked=False,
                )
            )

        listing.allocated_weight_grams += cargo.total_weight_grams
        listing.allocated_floor_area_mm2 += new_area

        await db.commit()

    return await get_authorized_booking(db, trader_id, "TRADER", booking.id)


async def release_hold_allocation(
    db: AsyncSession,
    alloc: CapacityAllocation,
    new_alloc_status: AllocationStatus,
    new_booking_status: BookingStatus,
    actor_user_id: uuid.UUID | None,
    notes: str,
) -> None:
    """Releases an active HOLD allocation, frees floor rects, and updates booking status."""
    listing = await db.scalar(
        select(CapacityListing)
        .where(CapacityListing.id == alloc.listing_id)
        .with_for_update()
    )
    if alloc.status != AllocationStatus.ACTIVE.value:
        return

    alloc.status = new_alloc_status.value
    await db.execute(
        delete(CapacityFloorRect).where(CapacityFloorRect.allocation_id == alloc.id)
    )

    if listing is not None:
        listing.allocated_weight_grams = max(0, listing.allocated_weight_grams - alloc.weight_grams)
        listing.allocated_floor_area_mm2 = max(
            0, listing.allocated_floor_area_mm2 - alloc.floor_area_mm2
        )

    if alloc.booking_id is not None:
        booking = await db.get(Booking, alloc.booking_id)
        if booking is not None and booking.status in {
            BookingStatus.RESERVED.value,
            BookingStatus.PAYMENT_PENDING.value,
        }:
            prev = booking.status
            booking.status = new_booking_status.value
            db.add(
                BookingStatusHistory(
                    booking_id=booking.id,
                    from_status=prev,
                    to_status=new_booking_status.value,
                    actor_user_id=actor_user_id,
                    notes=notes,
                )
            )


async def cancel_booking_hold(
    db: AsyncSession,
    user_id: uuid.UUID,
    role: str,
    booking_id: uuid.UUID,
) -> Booking:
    booking = await get_authorized_booking(db, user_id, role, booking_id)
    if booking.status not in {
        BookingStatus.RESERVED.value,
        BookingStatus.PAYMENT_PENDING.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel booking in {booking.status} status",
        )

    async with lock_listing_context(db, booking.listing_id):
        alloc = await db.scalar(
            select(CapacityAllocation).where(
                CapacityAllocation.booking_id == booking.id,
                CapacityAllocation.status == AllocationStatus.ACTIVE.value,
            )
        )
        if alloc is not None:
            await release_hold_allocation(
                db,
                alloc,
                AllocationStatus.RELEASED,
                BookingStatus.CANCELLED,
                user_id,
                "Cancelled by trader",
            )
        else:
            prev = booking.status
            booking.status = BookingStatus.CANCELLED.value
            db.add(
                BookingStatusHistory(
                    booking_id=booking.id,
                    from_status=prev,
                    to_status=BookingStatus.CANCELLED.value,
                    actor_user_id=user_id,
                    notes="Cancelled by trader",
                )
            )
        await db.commit()

    return await get_authorized_booking(db, user_id, role, booking.id)


async def list_user_bookings(
    db: AsyncSession,
    user_id: uuid.UUID,
    role: str,
) -> list[Booking]:
    stmt = (
        select(Booking)
        .options(selectinload(Booking.history))
        .order_by(Booking.created_at.desc())
    )
    if role == "TRADER":
        stmt = stmt.where(Booking.trader_id == user_id)
    elif role == "PROVIDER":
        provider = await db.scalar(
            select(ProviderProfile).where(ProviderProfile.user_id == user_id)
        )
        if provider is None:
            return []
        stmt = stmt.where(Booking.provider_id == provider.id)
    elif role != "ADMIN":
        return []

    return list((await db.scalars(stmt)).all())


async def get_authorized_booking(
    db: AsyncSession,
    user_id: uuid.UUID,
    role: str,
    booking_id: uuid.UUID,
) -> Booking:
    booking = await db.scalar(
        select(Booking)
        .options(selectinload(Booking.history))
        .execution_options(populate_existing=True)
        .where(Booking.id == booking_id)
    )
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    if role == "ADMIN":
        return booking
    if role == "TRADER" and booking.trader_id == user_id:
        return booking
    if role == "PROVIDER":
        provider = await db.scalar(
            select(ProviderProfile).where(ProviderProfile.user_id == user_id)
        )
        if provider is not None and booking.provider_id == provider.id:
            return booking

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")


async def get_participant_booking(
    db: AsyncSession,
    user_id: uuid.UUID,
    role: str,
    booking_id: uuid.UUID,
    *,
    allow_driver: bool = True,
) -> Booking:
    """Authorizes trader, provider, admin, or (optionally) assigned journey driver."""
    from app.modules.journeys.models import Journey

    booking = await db.scalar(
        select(Booking)
        .options(selectinload(Booking.history))
        .execution_options(populate_existing=True)
        .where(Booking.id == booking_id)
    )
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    if role == "ADMIN":
        return booking
    if role == "TRADER" and booking.trader_id == user_id:
        return booking
    if role == "PROVIDER":
        provider = await db.scalar(
            select(ProviderProfile).where(ProviderProfile.user_id == user_id)
        )
        if provider is not None and booking.provider_id == provider.id:
            return booking
    if allow_driver and role == "DRIVER":
        listing = await db.get(CapacityListing, booking.listing_id)
        if listing is not None:
            journey = await db.get(Journey, listing.journey_id)
            if journey is not None and journey.driver_user_id == user_id:
                return booking

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
