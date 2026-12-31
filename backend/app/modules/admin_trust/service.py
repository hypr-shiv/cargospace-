import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.admin_trust.schemas import ProviderDecisionRequest
from app.modules.providers.models import (
    DocStatus,
    ProviderProfile,
    TrustTier,
    VerificationHistory,
    VerificationStatus,
)


async def list_pending_providers(db: AsyncSession) -> list[ProviderProfile]:
    result = await db.scalars(
        select(ProviderProfile)
        .options(
            selectinload(ProviderProfile.documents),
            selectinload(ProviderProfile.history),
        )
        .where(ProviderProfile.verification_status == VerificationStatus.PENDING_REVIEW.value)
        .order_by(ProviderProfile.submitted_at.asc())
    )
    return list(result.all())


async def decide_provider_verification(
    db: AsyncSession,
    admin_user_id: uuid.UUID,
    provider_id: uuid.UUID,
    payload: ProviderDecisionRequest,
) -> ProviderProfile:
    profile = await db.scalar(
        select(ProviderProfile)
        .options(
            selectinload(ProviderProfile.documents),
            selectinload(ProviderProfile.history),
        )
        .where(ProviderProfile.id == provider_id)
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider application not found",
        )

    previous_status = profile.verification_status
    now = datetime.now(UTC)

    if payload.decision == "APPROVE":
        if payload.trust_tier == TrustTier.NONE:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Approved provider must be assigned TIER_1 or TIER_2",
            )
        profile.verification_status = VerificationStatus.APPROVED.value
        profile.trust_tier = payload.trust_tier.value
        profile.verified_at = now
        profile.rejection_reason = None
        for doc in profile.documents:
            doc.status = DocStatus.VERIFIED.value
    else:
        if not payload.notes or not payload.notes.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Rejection notes are required when rejecting a provider",
            )
        profile.verification_status = VerificationStatus.REJECTED.value
        profile.trust_tier = TrustTier.NONE.value
        profile.rejection_reason = payload.notes.strip()
        for doc in profile.documents:
            doc.status = DocStatus.REJECTED.value

    db.add(
        VerificationHistory(
            provider_id=profile.id,
            actor_user_id=admin_user_id,
            previous_status=previous_status,
            new_status=profile.verification_status,
            assigned_tier=profile.trust_tier,
            notes=payload.notes.strip() if payload.notes else None,
        )
    )
    await db.commit()

    refreshed = await db.scalar(
        select(ProviderProfile)
        .options(
            selectinload(ProviderProfile.documents),
            selectinload(ProviderProfile.history),
        )
        .execution_options(populate_existing=True)
        .where(ProviderProfile.id == provider_id)
    )
    assert refreshed is not None
    return refreshed
