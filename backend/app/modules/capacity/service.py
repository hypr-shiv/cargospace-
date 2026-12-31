import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.capacity.models import (
    AllocationStatus,
    AllocationType,
    CapacityAllocation,
    CapacityFloorRect,
    CapacityListing,
)
from app.modules.capacity.schemas import (
    CapacityLayoutRead,
    CapacityListingCreate,
    CapacityListingRead,
    FloorRectRead,
)
from app.modules.fleet.models import TransportAsset
from app.modules.journeys.models import Journey
from app.modules.providers.models import ProviderProfile, VerificationStatus


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def serialize_listing(listing: CapacityListing) -> CapacityListingRead:
    return CapacityListingRead(
        id=listing.id,
        journey_id=listing.journey_id,
        asset_id=listing.asset_id,
        provider_id=listing.provider_id,
        usable_length_mm=listing.usable_length_mm,
        usable_width_mm=listing.usable_width_mm,
        usable_height_mm=listing.usable_height_mm,
        door_width_mm=listing.door_width_mm,
        door_height_mm=listing.door_height_mm,
        clearance_mm=listing.clearance_mm,
        usable_weight_grams=listing.usable_weight_grams,
        allocated_weight_grams=listing.allocated_weight_grams,
        remaining_weight_grams=listing.usable_weight_grams - listing.allocated_weight_grams,
        usable_floor_area_mm2=listing.usable_floor_area_mm2,
        allocated_floor_area_mm2=listing.allocated_floor_area_mm2,
        remaining_floor_area_mm2=listing.usable_floor_area_mm2 - listing.allocated_floor_area_mm2,
        price_per_kg_paise=listing.price_per_kg_paise,
        volumetric_divisor=listing.volumetric_divisor,
        accepted_categories=listing.accepted_categories,
        excluded_flags=listing.excluded_flags,
        cut_off_at=listing.cut_off_at,
        status=listing.status,
        created_at=listing.created_at,
    )


async def create_capacity_listing(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: CapacityListingCreate,
) -> CapacityListing:
    provider = await db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user_id))
    if provider is None or provider.verification_status != VerificationStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approved provider profile required to publish capacity",
        )

    journey = await db.scalar(
        select(Journey).where(
            Journey.id == payload.journey_id,
            Journey.provider_id == provider.id,
        )
    )
    if journey is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Journey not found")

    if _as_utc(payload.cut_off_at) > _as_utc(journey.departure_at):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="cut_off_at cannot be after journey departure_at",
        )

    asset = await db.scalar(
        select(TransportAsset).where(
            TransportAsset.id == journey.asset_id,
            TransportAsset.provider_id == provider.id,
        )
    )
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    eff_length_mm = asset.internal_length_mm - asset.clearance_mm
    eff_width_mm = asset.internal_width_mm - asset.clearance_mm
    if eff_length_mm <= 0 or eff_width_mm <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Effective truck floor dimensions must be positive after clearance",
        )

    if payload.offline_occupied_length_mm > eff_length_mm:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="offline_occupied_length_mm exceeds effective truck length",
        )
    if payload.offline_occupied_weight_grams > asset.max_payload_grams:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="offline_occupied_weight_grams exceeds truck max payload",
        )

    usable_floor_area = eff_length_mm * eff_width_mm
    offline_area = payload.offline_occupied_length_mm * eff_width_mm

    listing = CapacityListing(
        journey_id=journey.id,
        asset_id=asset.id,
        provider_id=provider.id,
        usable_length_mm=asset.internal_length_mm,
        usable_width_mm=asset.internal_width_mm,
        usable_height_mm=asset.internal_height_mm,
        door_width_mm=asset.door_width_mm,
        door_height_mm=asset.door_height_mm,
        clearance_mm=asset.clearance_mm,
        usable_weight_grams=asset.max_payload_grams,
        allocated_weight_grams=payload.offline_occupied_weight_grams,
        usable_floor_area_mm2=usable_floor_area,
        allocated_floor_area_mm2=offline_area,
        price_per_kg_paise=payload.price_per_kg_paise,
        volumetric_divisor=payload.volumetric_divisor,
        accepted_categories=payload.accepted_categories,
        excluded_flags=payload.excluded_flags,
        cut_off_at=payload.cut_off_at,
    )
    db.add(listing)
    await db.flush()

    if payload.offline_occupied_length_mm > 0 or payload.offline_occupied_weight_grams > 0:
        alloc = CapacityAllocation(
            listing_id=listing.id,
            booking_id=None,
            allocation_type=AllocationType.OFFLINE_OCCUPANCY.value,
            status=AllocationStatus.ACTIVE.value,
            weight_grams=payload.offline_occupied_weight_grams,
            floor_area_mm2=offline_area,
            expires_at=None,
        )
        db.add(alloc)
        await db.flush()

        if payload.offline_occupied_length_mm > 0:
            db.add(
                CapacityFloorRect(
                    listing_id=listing.id,
                    allocation_id=alloc.id,
                    label="Offline Cargo (Cab)",
                    x_mm=0,
                    y_mm=0,
                    length_mm=payload.offline_occupied_length_mm,
                    width_mm=eff_width_mm,
                    used_height_mm=asset.internal_height_mm,
                    rotated=False,
                    is_locked=True,
                )
            )

    await db.commit()
    await db.refresh(listing)
    return listing


async def get_listing_or_404(db: AsyncSession, listing_id: uuid.UUID) -> CapacityListing:
    listing = await db.scalar(select(CapacityListing).where(CapacityListing.id == listing_id))
    if listing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Capacity listing not found",
        )
    return listing


async def list_provider_listings(
    db: AsyncSession, user_id: uuid.UUID
) -> list[CapacityListing]:
    provider = await db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user_id))
    if provider is None:
        return []
    result = await db.scalars(
        select(CapacityListing)
        .where(CapacityListing.provider_id == provider.id)
        .order_by(CapacityListing.created_at.desc())
    )
    return list(result.all())


async def get_listing_layout(db: AsyncSession, listing_id: uuid.UUID) -> CapacityLayoutRead:
    listing = await get_listing_or_404(db, listing_id)
    now = datetime.now(UTC)

    rows = (
        await db.execute(
            select(CapacityFloorRect, CapacityAllocation)
            .join(CapacityAllocation, CapacityFloorRect.allocation_id == CapacityAllocation.id)
            .where(
                CapacityFloorRect.listing_id == listing_id,
                CapacityAllocation.status == AllocationStatus.ACTIVE.value,
                (CapacityAllocation.expires_at.is_(None))
                | (CapacityAllocation.expires_at > now),
            )
            .order_by(CapacityFloorRect.x_mm.asc(), CapacityFloorRect.y_mm.asc())
        )
    ).all()

    rects = [
        FloorRectRead(
            id=rect.id,
            allocation_id=alloc.id,
            booking_id=alloc.booking_id,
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
    ]

    return CapacityLayoutRead(
        listing_id=listing.id,
        usable_length_mm=listing.usable_length_mm,
        usable_width_mm=listing.usable_width_mm,
        usable_height_mm=listing.usable_height_mm,
        clearance_mm=listing.clearance_mm,
        effective_length_mm=listing.usable_length_mm - listing.clearance_mm,
        effective_width_mm=listing.usable_width_mm - listing.clearance_mm,
        rects=rects,
    )
