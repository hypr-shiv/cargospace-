import uuid
from math import ceil

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.integrations.base import GeocodeResult, MapsProvider
from app.modules.cargo.models import CargoPackage, CargoRequirement
from app.modules.cargo.schemas import CargoRequirementCreate
from app.modules.journeys.service import resolve_location


async def create_cargo_requirement(
    db: AsyncSession,
    trader_id: uuid.UUID,
    payload: CargoRequirementCreate,
    maps: MapsProvider,
) -> CargoRequirement:
    if payload.pickup_lat is not None and payload.pickup_lng is not None:
        pickup = GeocodeResult(
            lat=payload.pickup_lat,
            lng=payload.pickup_lng,
            formatted_address=payload.pickup_name.strip(),
        )
    else:
        pickup = await resolve_location(db, payload.pickup_name, maps)

    if payload.drop_lat is not None and payload.drop_lng is not None:
        drop = GeocodeResult(
            lat=payload.drop_lat,
            lng=payload.drop_lng,
            formatted_address=payload.drop_name.strip(),
        )
    else:
        drop = await resolve_location(db, payload.drop_name, maps)

    total_weight = 0
    total_vol_cm3 = 0
    min_footprint_mm2 = 0

    for pkg in payload.packages:
        total_weight += pkg.weight_grams * pkg.quantity
        # Store volume in cm3 (1 cm3 = 1000 mm3)
        pkg_vol_cm3 = ceil((pkg.length_mm * pkg.width_mm * pkg.height_mm) / 1000)
        total_vol_cm3 += pkg_vol_cm3 * pkg.quantity

        pkg_area = pkg.length_mm * pkg.width_mm
        if pkg.is_stackable:
            # Conservative lower-bound footprint assuming max_stack_layers
            min_cols = ceil(pkg.quantity / pkg.max_stack_layers)
            min_footprint_mm2 += pkg_area * min_cols
        else:
            min_footprint_mm2 += pkg_area * pkg.quantity

    req = CargoRequirement(
        trader_id=trader_id,
        category=payload.category.value,
        handling_flags=[f.strip().upper() for f in payload.handling_flags],
        pickup_name=payload.pickup_name.strip(),
        pickup_lat=pickup.lat,
        pickup_lng=pickup.lng,
        drop_name=payload.drop_name.strip(),
        drop_lat=drop.lat,
        drop_lng=drop.lng,
        preferred_date_from=payload.preferred_date_from,
        preferred_date_to=payload.preferred_date_to,
        total_weight_grams=total_weight,
        total_volume_cm3=total_vol_cm3,
        min_footprint_mm2=min_footprint_mm2,
    )
    db.add(req)
    await db.flush()

    for pkg in payload.packages:
        db.add(
            CargoPackage(
                cargo_requirement_id=req.id,
                sku_label=pkg.sku_label.strip(),
                length_mm=pkg.length_mm,
                width_mm=pkg.width_mm,
                height_mm=pkg.height_mm,
                weight_grams=pkg.weight_grams,
                quantity=pkg.quantity,
                is_stackable=pkg.is_stackable,
                can_rotate=pkg.can_rotate,
                max_stack_layers=pkg.max_stack_layers,
            )
        )

    await db.commit()
    return await get_owned_cargo_requirement(db, trader_id, req.id)


async def list_my_cargo_requirements(
    db: AsyncSession, trader_id: uuid.UUID
) -> list[CargoRequirement]:
    result = await db.scalars(
        select(CargoRequirement)
        .options(selectinload(CargoRequirement.packages))
        .where(CargoRequirement.trader_id == trader_id)
        .order_by(CargoRequirement.created_at.desc())
    )
    return list(result.all())


async def get_owned_cargo_requirement(
    db: AsyncSession, trader_id: uuid.UUID, cargo_id: uuid.UUID
) -> CargoRequirement:
    req = await db.scalar(
        select(CargoRequirement)
        .options(selectinload(CargoRequirement.packages))
        .execution_options(populate_existing=True)
        .where(
            CargoRequirement.id == cargo_id,
            CargoRequirement.trader_id == trader_id,
        )
    )
    if req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cargo requirement not found",
        )
    return req
