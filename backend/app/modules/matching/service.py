import uuid
from datetime import UTC, datetime
from math import ceil

from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.capacity.models import (
    AllocationStatus,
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
from app.modules.journeys.models import Journey
from app.modules.matching.corridor import matches_corridor
from app.modules.matching.schemas import (
    LayoutPreviewRead,
    MatchingCandidateRead,
    MatchingSearchRequest,
    MatchingSearchResponse,
    PreviewRectRead,
)
from app.modules.providers.models import ProviderProfile, TrustTier, VerificationStatus


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _chargeable_price(
    actual_weight_grams: int,
    total_volume_cm3: int,
    volumetric_divisor: int,
    price_per_kg_paise: int,
) -> tuple[int, int, int]:
    # Volumetric weight (kg) = volume_cm3 / volumetric_divisor -> * 1000 for grams
    vol_grams = ceil((total_volume_cm3 * 1000) / volumetric_divisor)
    chargeable = max(actual_weight_grams, vol_grams)
    price_paise = ceil((chargeable * price_per_kg_paise) / 1000)
    return vol_grams, chargeable, price_paise


async def search_matching_capacity(
    db: AsyncSession,
    trader_id: uuid.UUID,
    payload: MatchingSearchRequest,
) -> MatchingSearchResponse:
    cargo = await get_owned_cargo_requirement(db, trader_id, payload.cargo_requirement_id)
    now = datetime.now(UTC)

    # Stage 1: SQL / PostGIS + scalar lower-bound filtering
    stmt = (
        select(CapacityListing, Journey, ProviderProfile)
        .join(Journey, CapacityListing.journey_id == Journey.id)
        .join(ProviderProfile, CapacityListing.provider_id == ProviderProfile.id)
        .where(
            CapacityListing.status == ListingStatus.OPEN.value,
            ProviderProfile.verification_status == VerificationStatus.APPROVED.value,
            (CapacityListing.usable_weight_grams - CapacityListing.allocated_weight_grams)
            >= cargo.total_weight_grams,
            (CapacityListing.usable_floor_area_mm2 - CapacityListing.allocated_floor_area_mm2)
            >= cargo.min_footprint_mm2,
        )
    )

    bind = db.get_bind()
    is_postgres = bind is not None and bind.dialect.name == "postgresql"
    if is_postgres:
        pickup_wkt = f"POINT({cargo.pickup_lng} {cargo.pickup_lat})"
        drop_wkt = f"POINT({cargo.drop_lng} {cargo.drop_lat})"
        pickup_geog = func.ST_GeogFromText(pickup_wkt)
        drop_geog = func.ST_GeogFromText(drop_wkt)
        stmt = stmt.where(
            CapacityListing.cut_off_at > now,
            func.ST_DWithin(Journey.route_geom, pickup_geog, payload.pickup_radius_km * 1000),
            func.ST_DWithin(Journey.route_geom, drop_geog, payload.drop_radius_km * 1000),
            func.ST_LineLocatePoint(
                cast(Journey.route_geom, Geometry),
                func.ST_GeomFromText(pickup_wkt, 4326),
            )
            < func.ST_LineLocatePoint(
                cast(Journey.route_geom, Geometry),
                func.ST_GeomFromText(drop_wkt, 4326),
            ),
        )

    rows = (await db.execute(stmt)).all()

    stage1_filtered: list[tuple[CapacityListing, Journey, ProviderProfile]] = []
    for listing, journey, provider in rows:
        if _as_utc(listing.cut_off_at) <= now:
            continue

        dep_date = _as_utc(journey.departure_at).date()
        if cargo.preferred_date_from and dep_date < cargo.preferred_date_from:
            continue
        if cargo.preferred_date_to and dep_date > cargo.preferred_date_to:
            continue

        if cargo.category not in listing.accepted_categories:
            continue
        excluded_upper = {f.upper() for f in listing.excluded_flags}
        if any(flag.upper() in excluded_upper for flag in cargo.handling_flags):
            continue

        if not is_postgres:
            ok, _, _ = matches_corridor(
                journey.route_coords,
                cargo.pickup_lat,
                cargo.pickup_lng,
                cargo.drop_lat,
                cargo.drop_lng,
                payload.pickup_radius_km,
                payload.drop_radius_km,
            )
            if not ok:
                continue

        stage1_filtered.append((listing, journey, provider))

    # Cap Stage-2 2D packing to top 30 Stage-1 candidates
    stage1_filtered.sort(key=lambda item: item[0].price_per_kg_paise)
    top_candidates = stage1_filtered[:30]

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

    matches: list[MatchingCandidateRead] = []
    for listing, journey, provider in top_candidates:
        rect_rows = (
            await db.execute(
                select(CapacityFloorRect, CapacityAllocation)
                .join(
                    CapacityAllocation,
                    CapacityFloorRect.allocation_id == CapacityAllocation.id,
                )
                .where(
                    CapacityFloorRect.listing_id == listing.id,
                    CapacityAllocation.status == AllocationStatus.ACTIVE.value,
                )
            )
        ).all()

        existing_rects = [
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
            for rect, alloc in rect_rows
            if alloc.expires_at is None or _as_utc(alloc.expires_at) > now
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

        outcome = pack_floor_2d(box, existing_rects, pkg_specs)
        if not outcome.feasible:
            continue

        preview_rects: list[PreviewRectRead] = []
        for ex in existing_rects:
            repacked = outcome.repacked_existing.get(ex.id)
            preview_rects.append(
                PreviewRectRead(
                    id=ex.id,
                    label=ex.label,
                    allocation_type=ex.allocation_type,  # type: ignore[arg-type]
                    x_mm=repacked.x_mm if repacked else ex.x_mm,
                    y_mm=repacked.y_mm if repacked else ex.y_mm,
                    length_mm=repacked.length_mm if repacked else ex.length_mm,
                    width_mm=repacked.width_mm if repacked else ex.width_mm,
                    used_height_mm=ex.used_height_mm,
                    rotated=repacked.rotated if repacked else ex.rotated,
                    is_locked=ex.is_locked,
                )
            )
        for idx, nr in enumerate(outcome.new_rects):
            preview_rects.append(
                PreviewRectRead(
                    id=f"candidate-{idx}",
                    label=nr.label,
                    allocation_type="CANDIDATE",
                    x_mm=nr.x_mm,
                    y_mm=nr.y_mm,
                    length_mm=nr.length_mm,
                    width_mm=nr.width_mm,
                    used_height_mm=nr.used_height_mm,
                    rotated=nr.rotated,
                    is_locked=False,
                )
            )

        vol_grams, chargeable_grams, est_price_paise = _chargeable_price(
            cargo.total_weight_grams,
            cargo.total_volume_cm3,
            listing.volumetric_divisor,
            listing.price_per_kg_paise,
        )

        matches.append(
            MatchingCandidateRead(
                listing_id=listing.id,
                journey_id=journey.id,
                provider_id=provider.id,
                provider_name=provider.business_name,
                trust_tier=TrustTier(provider.trust_tier),
                origin_name=journey.origin_name,
                destination_name=journey.destination_name,
                departure_at=journey.departure_at,
                estimated_arrival_at=journey.estimated_arrival_at,
                cut_off_at=listing.cut_off_at,
                distance_meters=journey.distance_meters,
                duration_seconds=journey.duration_seconds,
                remaining_weight_grams=listing.usable_weight_grams - listing.allocated_weight_grams,
                actual_weight_grams=cargo.total_weight_grams,
                volumetric_weight_grams=vol_grams,
                chargeable_weight_grams=chargeable_grams,
                price_per_kg_paise=listing.price_per_kg_paise,
                estimated_price_paise=est_price_paise,
                used_repack=outcome.used_repack,
                layout_preview=LayoutPreviewRead(
                    effective_length_mm=box.effective_length_mm,
                    effective_width_mm=box.effective_width_mm,
                    effective_height_mm=box.usable_height_mm,
                    rects=preview_rects,
                ),
            )
        )

    def _tier_rank(t: TrustTier) -> int:
        return 0 if t == TrustTier.TIER_2 else 1

    if payload.sort_by == "DEPARTURE":
        matches.sort(
            key=lambda m: (m.departure_at, _tier_rank(m.trust_tier), m.estimated_price_paise)
        )
    elif payload.sort_by == "DURATION":
        matches.sort(
            key=lambda m: (m.duration_seconds, _tier_rank(m.trust_tier), m.estimated_price_paise)
        )
    else:
        matches.sort(
            key=lambda m: (m.estimated_price_paise, _tier_rank(m.trust_tier), m.departure_at)
        )

    return MatchingSearchResponse(
        cargo_requirement_id=cargo.id,
        stage1_candidates=len(stage1_filtered),
        matches=matches,
    )
