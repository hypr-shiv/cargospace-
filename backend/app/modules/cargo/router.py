import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.integrations.base import MapsProvider
from app.integrations.factory import get_maps_provider
from app.modules.cargo.schemas import CargoRequirementCreate, CargoRequirementRead
from app.modules.cargo.service import (
    create_cargo_requirement,
    get_owned_cargo_requirement,
    list_my_cargo_requirements,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/cargo-requirements", tags=["Cargo Requirements"])


@router.post("", response_model=CargoRequirementRead, status_code=status.HTTP_201_CREATED)
async def submit_cargo_requirement(
    payload: CargoRequirementCreate,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    maps: Annotated[MapsProvider, Depends(get_maps_provider)],
) -> CargoRequirementRead:
    req = await create_cargo_requirement(db, user.id, payload, maps)
    return CargoRequirementRead.model_validate(req)


@router.get("", response_model=list[CargoRequirementRead])
async def get_my_cargo_requirements(
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[CargoRequirementRead]:
    items = await list_my_cargo_requirements(db, user.id)
    return [CargoRequirementRead.model_validate(item) for item in items]


@router.get("/{cargo_id}", response_model=CargoRequirementRead)
async def get_cargo_requirement(
    cargo_id: uuid.UUID,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CargoRequirementRead:
    req = await get_owned_cargo_requirement(db, user.id, cargo_id)
    return CargoRequirementRead.model_validate(req)
