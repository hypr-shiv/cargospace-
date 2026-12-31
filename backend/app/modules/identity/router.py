from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import FirebaseClaims, get_current_user, verify_firebase_token
from app.modules.identity.models import User
from app.modules.identity.schemas import AuthSyncRequest, AuthSyncResponse, UserRead
from app.modules.identity.service import sync_firebase_user

router = APIRouter(tags=["Identity & Auth"])


@router.post("/auth/sync", response_model=AuthSyncResponse)
async def sync_user_profile(
    payload: AuthSyncRequest,
    claims: Annotated[FirebaseClaims, Depends(verify_firebase_token)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthSyncResponse:
    user, is_new = await sync_firebase_user(db, claims, payload)
    return AuthSyncResponse(is_new_user=is_new, user=UserRead.model_validate(user))


@router.get("/users/me", response_model=UserRead)
async def read_current_user(
    user: Annotated[User, Depends(get_current_user)],
) -> UserRead:
    return UserRead.model_validate(user)
