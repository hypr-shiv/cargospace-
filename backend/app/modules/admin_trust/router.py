import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.integrations.base import ObjectStorage
from app.integrations.factory import get_object_storage
from app.modules.admin_trust.schemas import ProviderDecisionRequest
from app.modules.admin_trust.service import (
    decide_provider_verification,
    list_pending_providers,
)
from app.modules.identity.models import User
from app.modules.providers.schemas import ProviderProfileRead
from app.modules.providers.service import serialize_provider_profile

router = APIRouter(prefix="/admin", tags=["Admin Trust"])


@router.get("/providers/pending", response_model=list[ProviderProfileRead])
async def get_pending_providers(
    _: Annotated[User, Depends(require_roles("ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> list[ProviderProfileRead]:
    profiles = await list_pending_providers(db)
    return [await serialize_provider_profile(p, storage) for p in profiles]


@router.post("/providers/{provider_id}/decision", response_model=ProviderProfileRead)
async def submit_provider_decision(
    provider_id: uuid.UUID,
    payload: ProviderDecisionRequest,
    admin_user: Annotated[User, Depends(require_roles("ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> ProviderProfileRead:
    profile = await decide_provider_verification(db, admin_user.id, provider_id, payload)
    return await serialize_provider_profile(profile, storage)
