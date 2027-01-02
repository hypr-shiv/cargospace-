from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import FirebaseClaims
from app.modules.identity.models import SELF_REGISTER_ROLES, User, UserRole
from app.modules.identity.schemas import AuthSyncRequest


def _can_assume_admin(claims: FirebaseClaims, existing: User | None) -> bool:
    if existing is not None and existing.role == UserRole.ADMIN.value:
        return True
    if claims.email and claims.email.lower() in {e.lower() for e in settings.ADMIN_EMAILS}:
        return True
    return settings.APP_ENV == "development" and settings.ALLOW_DEV_ADMIN_LOGIN


async def sync_firebase_user(
    db: AsyncSession,
    claims: FirebaseClaims,
    payload: AuthSyncRequest,
) -> tuple[User, bool]:
    existing = await db.scalar(select(User).where(User.firebase_uid == claims.uid))
    if existing is not None:
        if payload.switch_role:
            if payload.requested_role not in SELF_REGISTER_ROLES and not _can_assume_admin(
                claims, existing
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot self-register with ADMIN role",
                )
        updated = False
        if payload.switch_role and existing.role != payload.requested_role.value:
            existing.role = payload.requested_role.value
            updated = True
        if claims.phone_number and existing.phone != claims.phone_number:
            existing.phone = claims.phone_number
            updated = True
        if claims.email and existing.email != claims.email:
            existing.email = claims.email
            updated = True
        if payload.full_name and not existing.full_name:
            existing.full_name = payload.full_name
            updated = True
        if updated:
            await db.commit()
            await db.refresh(existing)
        return existing, False

    if payload.requested_role not in SELF_REGISTER_ROLES and not _can_assume_admin(claims, None):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot self-register with ADMIN role",
        )

    user = User(
        firebase_uid=claims.uid,
        role=payload.requested_role.value,
        full_name=payload.full_name or claims.name,
        phone=claims.phone_number,
        email=claims.email,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user, True
