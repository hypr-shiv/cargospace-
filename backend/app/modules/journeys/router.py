from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.integrations.base import MapsProvider
from app.integrations.factory import get_maps_provider
from app.modules.identity.models import User
from app.modules.journeys.schemas import JourneyCreate, JourneyRead
from app.modules.journeys.service import create_journey, list_my_journeys

router = APIRouter(prefix="/journeys", tags=["Journeys"])


@router.post("", response_model=JourneyRead, status_code=status.HTTP_201_CREATED)
async def create_provider_journey(
    payload: JourneyCreate,
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    maps: Annotated[MapsProvider, Depends(get_maps_provider)],
) -> JourneyRead:
    journey = await create_journey(db, user.id, payload, maps)
    return JourneyRead.model_validate(journey)


@router.get("", response_model=list[JourneyRead])
async def get_my_journeys(
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[JourneyRead]:
    journeys = await list_my_journeys(db, user.id)
    return [JourneyRead.model_validate(j) for j in journeys]
