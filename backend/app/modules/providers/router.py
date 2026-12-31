from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_roles
from app.integrations.base import KYCVerifier, ObjectStorage
from app.integrations.factory import get_kyc_verifier, get_object_storage
from app.modules.identity.models import User
from app.modules.providers.schemas import (
    DocumentPresignRequest,
    DocumentPresignResponse,
    ProviderApplyRequest,
    ProviderProfileRead,
)
from app.modules.providers.service import (
    apply_or_update_provider,
    get_provider_by_user_id,
    presign_provider_document,
    serialize_provider_profile,
)

router = APIRouter(prefix="/providers", tags=["Providers"])


@router.post("/apply", response_model=ProviderProfileRead)
async def apply_provider(
    payload: ProviderApplyRequest,
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    kyc_verifier: Annotated[KYCVerifier, Depends(get_kyc_verifier)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> ProviderProfileRead:
    profile = await apply_or_update_provider(db, user.id, payload, kyc_verifier)
    return await serialize_provider_profile(profile, storage)


@router.get("/me", response_model=ProviderProfileRead)
async def get_my_provider_profile(
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> ProviderProfileRead:
    profile = await get_provider_by_user_id(db, user.id)
    return await serialize_provider_profile(profile, storage)


@router.post("/documents/presign", response_model=DocumentPresignResponse)
async def create_document_upload_url(
    payload: DocumentPresignRequest,
    user: Annotated[User, Depends(require_roles("PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> DocumentPresignResponse:
    return await presign_provider_document(db, user.id, payload, storage)
