import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.integrations.base import (
    NotificationSender,
    ObjectStorage,
    PaymentGateway,
    PayoutGateway,
)
from app.integrations.factory import (
    get_notification_sender,
    get_object_storage,
    get_payment_gateway,
    get_payout_gateway,
)
from app.modules.admin_trust.schemas import (
    DisputeCreateRequest,
    DisputeRead,
    DisputeResolveRequest,
    ProviderDecisionRequest,
    ReviewCreateRequest,
    ReviewRead,
    SettlementRecordRead,
)
from app.modules.admin_trust.service import (
    create_booking_dispute,
    create_booking_review,
    decide_provider_verification,
    list_all_disputes,
    list_booking_disputes,
    list_pending_providers,
    list_provider_reviews,
    resolve_dispute,
)
from app.modules.identity.models import User
from app.modules.payments.models import SettlementRecord
from app.modules.providers.schemas import ProviderProfileRead
from app.modules.providers.service import serialize_provider_profile
from app.workers.settlement_jobs import release_due_settlements

router = APIRouter(prefix="/admin", tags=["Admin Trust"])
trust_router = APIRouter(tags=["Reviews & Disputes"])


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


@router.get("/disputes", response_model=list[DisputeRead])
async def get_admin_disputes(
    _: Annotated[User, Depends(require_roles("ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> list[DisputeRead]:
    disputes = await list_all_disputes(db, status_filter)
    return [DisputeRead.model_validate(d) for d in disputes]


@router.post("/disputes/{dispute_id}/resolve", response_model=DisputeRead)
async def submit_dispute_resolution(
    dispute_id: uuid.UUID,
    payload: DisputeResolveRequest,
    admin_user: Annotated[User, Depends(require_roles("ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
    notifications: Annotated[NotificationSender, Depends(get_notification_sender)],
) -> DisputeRead:
    dispute = await resolve_dispute(db, admin_user, dispute_id, payload, gateway, notifications)
    return DisputeRead.model_validate(dispute)


@router.get("/settlements", response_model=list[SettlementRecordRead])
async def list_settlement_records(
    _: Annotated[User, Depends(require_roles("ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SettlementRecordRead]:
    rows = (
        await db.scalars(
            select(SettlementRecord).order_by(SettlementRecord.created_at.desc())
        )
    ).all()
    return [SettlementRecordRead.model_validate(r) for r in rows]


@router.post("/settlements/process-due", response_model=list[SettlementRecordRead])
async def process_due_settlements(
    _: Annotated[User, Depends(require_roles("ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    payout_gateway: Annotated[PayoutGateway, Depends(get_payout_gateway)],
) -> list[SettlementRecordRead]:
    released = await release_due_settlements(db, payout_gateway)
    return [SettlementRecordRead.model_validate(r) for r in released]


@trust_router.post(
    "/bookings/{booking_id}/reviews",
    response_model=ReviewRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_booking_review(
    booking_id: uuid.UUID,
    payload: ReviewCreateRequest,
    trader: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ReviewRead:
    review = await create_booking_review(db, trader, booking_id, payload)
    return ReviewRead.model_validate(review)


@trust_router.get("/providers/{provider_id}/reviews", response_model=list[ReviewRead])
async def get_provider_reviews(
    provider_id: uuid.UUID,
    _: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ReviewRead]:
    rows = await list_provider_reviews(db, provider_id)
    return [ReviewRead.model_validate(r) for r in rows]


@trust_router.post(
    "/bookings/{booking_id}/disputes",
    response_model=DisputeRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_booking_dispute(
    booking_id: uuid.UUID,
    payload: DisputeCreateRequest,
    actor: Annotated[User, Depends(require_roles("TRADER", "PROVIDER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DisputeRead:
    dispute = await create_booking_dispute(db, actor, booking_id, payload)
    return DisputeRead.model_validate(dispute)


@trust_router.get("/bookings/{booking_id}/disputes", response_model=list[DisputeRead])
async def get_booking_disputes(
    booking_id: uuid.UUID,
    actor: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DisputeRead]:
    rows = await list_booking_disputes(db, actor, booking_id)
    return [DisputeRead.model_validate(d) for d in rows]
