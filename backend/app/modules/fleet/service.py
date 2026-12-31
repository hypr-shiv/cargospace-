import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.fleet.models import TransportAsset
from app.modules.fleet.schemas import TransportAssetCreate, TransportAssetUpdate
from app.modules.providers.models import ProviderProfile, VerificationStatus


async def _get_approved_provider(db: AsyncSession, user_id: uuid.UUID) -> ProviderProfile:
    provider = await db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user_id))
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider profile not found",
        )
    if provider.verification_status != VerificationStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Provider verification must be APPROVED before managing fleet assets",
        )
    return provider


async def create_asset(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: TransportAssetCreate,
) -> TransportAsset:
    provider = await _get_approved_provider(db, user_id)
    asset = TransportAsset(
        provider_id=provider.id,
        registration_number=payload.registration_number,
        vehicle_type=payload.vehicle_type.value,
        internal_length_mm=payload.internal_length_mm,
        internal_width_mm=payload.internal_width_mm,
        internal_height_mm=payload.internal_height_mm,
        door_width_mm=payload.door_width_mm,
        door_height_mm=payload.door_height_mm,
        clearance_mm=payload.clearance_mm,
        max_payload_grams=payload.max_payload_grams,
        rc_expiry_date=payload.rc_expiry_date,
        permit_type=payload.permit_type.value,
        permit_expiry_date=payload.permit_expiry_date,
        fitness_expiry_date=payload.fitness_expiry_date,
        insurance_expiry_date=payload.insurance_expiry_date,
    )
    db.add(asset)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A vehicle with this registration number already exists",
        ) from exc
    await db.refresh(asset)
    return asset


async def list_my_assets(db: AsyncSession, user_id: uuid.UUID) -> list[TransportAsset]:
    provider = await db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user_id))
    if provider is None:
        return []
    result = await db.scalars(
        select(TransportAsset)
        .where(TransportAsset.provider_id == provider.id)
        .order_by(TransportAsset.created_at.desc())
    )
    return list(result.all())


async def get_owned_asset(
    db: AsyncSession,
    user_id: uuid.UUID,
    asset_id: uuid.UUID,
) -> TransportAsset:
    provider = await db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user_id))
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    asset = await db.scalar(
        select(TransportAsset).where(
            TransportAsset.id == asset_id,
            TransportAsset.provider_id == provider.id,
        )
    )
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


async def update_owned_asset(
    db: AsyncSession,
    user_id: uuid.UUID,
    asset_id: uuid.UUID,
    payload: TransportAssetUpdate,
) -> TransportAsset:
    await _get_approved_provider(db, user_id)
    asset = await get_owned_asset(db, user_id, asset_id)

    updates = payload.model_dump(exclude_unset=True)
    if "vehicle_type" in updates and updates["vehicle_type"] is not None:
        updates["vehicle_type"] = updates["vehicle_type"].value
    if "permit_type" in updates and updates["permit_type"] is not None:
        updates["permit_type"] = updates["permit_type"].value

    for field, value in updates.items():
        setattr(asset, field, value)

    if asset.door_width_mm > asset.internal_width_mm:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="door_width_mm cannot exceed internal_width_mm",
        )
    if asset.door_height_mm > asset.internal_height_mm:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="door_height_mm cannot exceed internal_height_mm",
        )

    await db.commit()
    await db.refresh(asset)
    return asset
