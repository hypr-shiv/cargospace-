import hashlib
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.base import GeocodeResult, MapsProvider
from app.modules.fleet.models import TransportAsset
from app.modules.identity.models import User
from app.modules.journeys.models import GeocodeCache, Journey
from app.modules.journeys.schemas import AssignDriverRequest, JourneyCreate
from app.modules.providers.models import ProviderProfile, VerificationStatus


def _hash_query(query: str) -> str:
    normalized = " ".join(query.strip().lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


async def resolve_location(
    db: AsyncSession,
    query: str,
    maps: MapsProvider,
) -> GeocodeResult:
    q_hash = _hash_query(query)
    cached = await db.scalar(select(GeocodeCache).where(GeocodeCache.query_hash == q_hash))
    if cached is not None:
        return GeocodeResult(
            lat=cached.lat,
            lng=cached.lng,
            formatted_address=cached.formatted_address,
        )

    result = await maps.geocode(query)
    db.add(
        GeocodeCache(
            query_hash=q_hash,
            query_text=query.strip()[:255],
            lat=result.lat,
            lng=result.lng,
            formatted_address=result.formatted_address[:512],
        )
    )
    await db.flush()
    return result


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
            detail="Provider verification must be APPROVED before creating journeys",
        )
    return provider


async def create_journey(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: JourneyCreate,
    maps: MapsProvider,
) -> Journey:
    provider = await _get_approved_provider(db, user_id)

    asset = await db.scalar(
        select(TransportAsset).where(
            TransportAsset.id == payload.asset_id,
            TransportAsset.provider_id == provider.id,
            TransportAsset.is_active.is_(True),
        )
    )
    if asset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active transport asset not found for provider",
        )

    if payload.origin_lat is not None and payload.origin_lng is not None:
        origin = GeocodeResult(
            lat=payload.origin_lat,
            lng=payload.origin_lng,
            formatted_address=payload.origin_name.strip(),
        )
    else:
        origin = await resolve_location(db, payload.origin_name, maps)

    if payload.destination_lat is not None and payload.destination_lng is not None:
        dest = GeocodeResult(
            lat=payload.destination_lat,
            lng=payload.destination_lng,
            formatted_address=payload.destination_name.strip(),
        )
    else:
        dest = await resolve_location(db, payload.destination_name, maps)

    route = await maps.get_route((origin.lat, origin.lng), (dest.lat, dest.lng))

    journey = Journey(
        provider_id=provider.id,
        asset_id=asset.id,
        origin_name=payload.origin_name.strip(),
        origin_lat=origin.lat,
        origin_lng=origin.lng,
        destination_name=payload.destination_name.strip(),
        destination_lat=dest.lat,
        destination_lng=dest.lng,
        route_geom=route.route_wkt,
        route_coords=route.route_coords,
        distance_meters=route.distance_meters,
        duration_seconds=route.duration_seconds,
        departure_at=payload.departure_at,
        estimated_arrival_at=payload.estimated_arrival_at,
    )
    db.add(journey)
    await db.commit()
    await db.refresh(journey)
    return journey


async def list_my_journeys(db: AsyncSession, user_id: uuid.UUID) -> list[Journey]:
    provider = await db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user_id))
    if provider is None:
        return []
    result = await db.scalars(
        select(Journey)
        .where(Journey.provider_id == provider.id)
        .order_by(Journey.departure_at.desc())
    )
    return list(result.all())


async def assign_driver_to_journey(
    db: AsyncSession,
    provider_user_id: uuid.UUID,
    journey_id: uuid.UUID,
    payload: AssignDriverRequest,
) -> Journey:
    provider = await _get_approved_provider(db, provider_user_id)
    journey = await db.scalar(
        select(Journey).where(
            Journey.id == journey_id,
            Journey.provider_id == provider.id,
        )
    )
    if journey is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Journey not found")

    driver: User | None = None
    if payload.driver_user_id is not None:
        driver = await db.get(User, payload.driver_user_id)
    elif payload.driver_identifier:
        ident = payload.driver_identifier.strip()
        if "@" in ident:
            driver = await db.scalar(select(User).where(User.email == ident))
        else:
            digits = "".join(ch for ch in ident if ch.isdigit())
            candidates = {ident}
            if len(digits) == 10:
                candidates.add(f"+91{digits}")
            elif len(digits) == 12 and digits.startswith("91"):
                candidates.add(f"+{digits}")
            for phone in candidates:
                driver = await db.scalar(select(User).where(User.phone == phone))
                if driver is not None:
                    break
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide driver_identifier (email or phone) or driver_user_id",
        )

    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver user account not found. Ask driver to sign in first.",
        )

    journey.driver_user_id = driver.id
    await db.commit()
    await db.refresh(journey)
    return journey
