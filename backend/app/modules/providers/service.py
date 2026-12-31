import re
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.integrations.base import KYCVerifier, ObjectStorage
from app.modules.providers.models import (
    ProviderDocument,
    ProviderProfile,
    TrustTier,
    VerificationHistory,
    VerificationStatus,
)
from app.modules.providers.schemas import (
    DocumentPresignRequest,
    DocumentPresignResponse,
    ProviderApplyRequest,
    ProviderDocumentRead,
    ProviderProfileRead,
    VerificationHistoryRead,
)


def _sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name.strip())
    return cleaned[:100] or "document"


async def apply_or_update_provider(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: ProviderApplyRequest,
    kyc_verifier: KYCVerifier,
) -> ProviderProfile:
    profile = await db.scalar(
        select(ProviderProfile).where(ProviderProfile.user_id == user_id)
    )

    now = datetime.now(UTC)
    if profile is None:
        previous_status = VerificationStatus.DRAFT.value
        profile = ProviderProfile(
            user_id=user_id,
            business_name=payload.business_name.strip(),
            business_type=payload.business_type.value,
            pan_number=payload.pan_number,
            gstin=payload.gstin,
            city=payload.city.strip(),
            state=payload.state.strip(),
            verification_status=VerificationStatus.DRAFT.value,
            trust_tier=TrustTier.NONE.value,
        )
        db.add(profile)
        await db.flush()
    else:
        if profile.verification_status in {
            VerificationStatus.APPROVED.value,
            VerificationStatus.SUSPENDED.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot modify profile in {profile.verification_status} status",
            )
        previous_status = profile.verification_status
        profile.business_name = payload.business_name.strip()
        profile.business_type = payload.business_type.value
        profile.pan_number = payload.pan_number
        profile.gstin = payload.gstin
        profile.city = payload.city.strip()
        profile.state = payload.state.strip()

    if payload.submit_for_review:
        kyc_result = await kyc_verifier.submit_provider_kyc(
            provider_id=str(profile.id),
            business_name=profile.business_name,
            pan_number=profile.pan_number,
            gstin=profile.gstin,
        )
        profile.verification_status = kyc_result.status
        profile.rejection_reason = None
        profile.submitted_at = now

        db.add(
            VerificationHistory(
                provider_id=profile.id,
                actor_user_id=user_id,
                previous_status=previous_status,
                new_status=kyc_result.status,
                assigned_tier=profile.trust_tier,
                notes=kyc_result.message,
            )
        )

    await db.commit()
    return await get_provider_by_user_id(db, user_id)


async def get_provider_by_user_id(
    db: AsyncSession, user_id: uuid.UUID
) -> ProviderProfile:
    profile = await db.scalar(
        select(ProviderProfile)
        .options(
            selectinload(ProviderProfile.documents),
            selectinload(ProviderProfile.history),
        )
        .execution_options(populate_existing=True)
        .where(ProviderProfile.user_id == user_id)
    )
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider profile not found. Submit application first.",
        )
    return profile


async def presign_provider_document(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: DocumentPresignRequest,
    storage: ObjectStorage,
) -> DocumentPresignResponse:
    profile = await get_provider_by_user_id(db, user_id)
    doc_id = uuid.uuid4()
    safe_name = _sanitize_filename(payload.file_name)
    object_key = f"providers/{profile.id}/{payload.doc_type.value.lower()}/{doc_id}_{safe_name}"

    presigned = await storage.create_presigned_upload(
        object_key=object_key,
        content_type=payload.content_type,
        expires_seconds=settings.S3_PRESIGN_EXPIRY_SECONDS,
    )

    doc = ProviderDocument(
        id=doc_id,
        provider_id=profile.id,
        doc_type=payload.doc_type.value,
        object_key=object_key,
        file_name=safe_name,
        content_type=payload.content_type,
        expiry_date=payload.expiry_date,
    )
    db.add(doc)
    await db.commit()

    return DocumentPresignResponse(
        document_id=doc.id,
        upload_url=presigned.upload_url,
        object_key=presigned.object_key,
        expires_in_seconds=presigned.expires_in_seconds,
    )


async def serialize_provider_profile(
    profile: ProviderProfile,
    storage: ObjectStorage,
) -> ProviderProfileRead:
    docs: list[ProviderDocumentRead] = []
    for doc in profile.documents:
        url = await storage.create_presigned_download(
            object_key=doc.object_key,
            expires_seconds=settings.S3_PRESIGN_EXPIRY_SECONDS,
        )
        doc_read = ProviderDocumentRead.model_validate(doc)
        doc_read.download_url = url
        docs.append(doc_read)

    history = [
        VerificationHistoryRead.model_validate(h)
        for h in sorted(profile.history, key=lambda item: item.created_at, reverse=True)
    ]

    return ProviderProfileRead(
        id=profile.id,
        user_id=profile.user_id,
        business_name=profile.business_name,
        business_type=profile.business_type,
        pan_number=profile.pan_number,
        gstin=profile.gstin,
        city=profile.city,
        state=profile.state,
        verification_status=profile.verification_status,
        trust_tier=profile.trust_tier,
        rejection_reason=profile.rejection_reason,
        submitted_at=profile.submitted_at,
        verified_at=profile.verified_at,
        created_at=profile.created_at,
        documents=docs,
        history=history,
    )
