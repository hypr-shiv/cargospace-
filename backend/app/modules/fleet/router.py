import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.modules.fleet.schemas import (
    TransportAssetCreate,
    TransportAssetRead,
    TransportAssetUpdate,
)
from app.modules.fleet.service import (
    create_asset,
    get_owned_asset,
    list_my_assets,
    update_owned_asset,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/assets", tags=["Fleet Assets"])


@router.post("", response_model=TransportAssetRead, status_code=status.HTTP_201_CREATED)
async def register_transport_asset(
    payload: TransportAssetCreate,
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TransportAssetRead:
    asset = await create_asset(db, user.id, payload)
    return TransportAssetRead.model_validate(asset)


@router.get("", response_model=list[TransportAssetRead])
async def get_my_transport_assets(
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TransportAssetRead]:
    assets = await list_my_assets(db, user.id)
    return [TransportAssetRead.model_validate(a) for a in assets]


@router.get("/{asset_id}", response_model=TransportAssetRead)
async def get_transport_asset(
    asset_id: uuid.UUID,
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TransportAssetRead:
    asset = await get_owned_asset(db, user.id, asset_id)
    return TransportAssetRead.model_validate(asset)


@router.patch("/{asset_id}", response_model=TransportAssetRead)
async def patch_transport_asset(
    asset_id: uuid.UUID,
    payload: TransportAssetUpdate,
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TransportAssetRead:
    asset = await update_owned_asset(db, user.id, asset_id, payload)
    return TransportAssetRead.model_validate(asset)
