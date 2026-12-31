import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.modules.capacity.schemas import (
    CapacityLayoutRead,
    CapacityListingCreate,
    CapacityListingRead,
)
from app.modules.capacity.service import (
    create_capacity_listing,
    get_listing_layout,
    get_listing_or_404,
    list_provider_listings,
    serialize_listing,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/capacity-listings", tags=["Capacity Listings"])


@router.post("", response_model=CapacityListingRead, status_code=status.HTTP_201_CREATED)
async def publish_capacity_listing(
    payload: CapacityListingCreate,
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CapacityListingRead:
    listing = await create_capacity_listing(db, user.id, payload)
    return serialize_listing(listing)


@router.get("/mine", response_model=list[CapacityListingRead])
async def get_my_capacity_listings(
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[CapacityListingRead]:
    listings = await list_provider_listings(db, user.id)
    return [serialize_listing(item) for item in listings]


@router.get("/{listing_id}", response_model=CapacityListingRead)
async def get_capacity_listing(
    listing_id: uuid.UUID,
    _: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CapacityListingRead:
    listing = await get_listing_or_404(db, listing_id)
    return serialize_listing(listing)


@router.get("/{listing_id}/layout", response_model=CapacityLayoutRead)
async def get_capacity_listing_layout(
    listing_id: uuid.UUID,
    _: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CapacityLayoutRead:
    return await get_listing_layout(db, listing_id)
