import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import firebase_admin
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth as firebase_auth
from firebase_admin import credentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class FirebaseClaims:
    uid: str
    email: str | None = None
    phone_number: str | None = None
    name: str | None = None


def init_firebase_app() -> None:
    if firebase_admin._apps:
        return
    if settings.FIREBASE_CREDENTIALS_JSON:
        cred = credentials.Certificate(json.loads(settings.FIREBASE_CREDENTIALS_JSON))
        firebase_admin.initialize_app(cred)
        return
    cred_path = settings.FIREBASE_CREDENTIALS_PATH
    if cred_path and Path(cred_path).is_file():
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
    elif settings.FIREBASE_PROJECT_ID:
        firebase_admin.initialize_app(options={"projectId": settings.FIREBASE_PROJECT_ID})


async def verify_firebase_token(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> FirebaseClaims:
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Firebase authorization token",
        )

    init_firebase_app()
    if not firebase_admin._apps:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase authentication is not configured on server",
        )

    try:
        decoded = await asyncio.to_thread(
            firebase_auth.verify_id_token,
            creds.credentials,
            check_revoked=True,
            clock_skew_seconds=60,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Firebase ID token",
        ) from exc

    return FirebaseClaims(
        uid=decoded["uid"],
        email=decoded.get("email"),
        phone_number=decoded.get("phone_number"),
        name=decoded.get("name"),
    )


async def get_current_user(
    claims: Annotated[FirebaseClaims, Depends(verify_firebase_token)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    from app.modules.identity.models import User

    user = await db.scalar(select(User).where(User.firebase_uid == claims.uid))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not synced. Call POST /api/v1/auth/sync first.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )
    return user


def require_roles(*allowed_roles: str):
    async def _role_guard(user=Depends(get_current_user)):  # noqa: B008
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return user

    return _role_guard
