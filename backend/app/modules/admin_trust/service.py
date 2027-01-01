import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.integrations.base import NotificationSender, PaymentGateway
from app.modules.admin_trust.models import Dispute, DisputeStatus, Review
from app.modules.admin_trust.schemas import (
    DisputeCreateRequest,
    DisputeResolveRequest,
    ProviderDecisionRequest,
    ReviewCreateRequest,
)
from app.modules.bookings.models import Booking, BookingStatus, BookingStatusHistory
from app.modules.bookings.service import get_authorized_booking
from app.modules.identity.models import User
from app.modules.payments.models import (
    LedgerEntryType,
    PaymentLedger,
    PaymentOrder,
    PaymentOrderStatus,
    Refund,
    RefundStatus,
    SettlementRecord,
    SettlementStatus,
    WebhookEvent,
)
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


async def create_booking_review(
    db: AsyncSession,
    trader: User,
    booking_id: uuid.UUID,
    payload: ReviewCreateRequest,
) -> Review:
    booking = await get_authorized_booking(db, trader.id, trader.role, booking_id)
    if booking.status != BookingStatus.DELIVERED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking can only be reviewed after DELIVERED status",
        )
    existing = await db.scalar(select(Review).where(Review.booking_id == booking.id))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Review already submitted for this booking",
        )

    review = Review(
        booking_id=booking.id,
        trader_id=trader.id,
        provider_id=booking.provider_id,
        rating=payload.rating,
        comment=payload.comment.strip() if payload.comment else None,
    )
    db.add(review)
    await db.commit()
    await db.refresh(review)
    return review


async def list_provider_reviews(db: AsyncSession, provider_id: uuid.UUID) -> list[Review]:
    rows = (
        await db.scalars(
            select(Review)
            .where(Review.provider_id == provider_id)
            .order_by(Review.created_at.desc())
        )
    ).all()
    return list(rows)


async def create_booking_dispute(
    db: AsyncSession,
    actor: User,
    booking_id: uuid.UUID,
    payload: DisputeCreateRequest,
) -> Dispute:
    booking = await get_authorized_booking(db, actor.id, actor.role, booking_id)
    if booking.status not in {
        BookingStatus.CONFIRMED.value,
        BookingStatus.LOADED.value,
        BookingStatus.IN_TRANSIT.value,
        BookingStatus.DELIVERED.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot open dispute while booking is {booking.status}",
        )

    open_existing = await db.scalar(
        select(Dispute).where(
            Dispute.booking_id == booking.id,
            Dispute.status.in_([DisputeStatus.OPEN.value, DisputeStatus.UNDER_REVIEW.value]),
        )
    )
    if open_existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active dispute already exists for this booking",
        )

    dispute = Dispute(
        booking_id=booking.id,
        opened_by_user_id=actor.id,
        reason=payload.reason.strip(),
        description=payload.description.strip(),
        evidence_keys=payload.evidence_keys,
        status=DisputeStatus.OPEN.value,
    )
    db.add(dispute)

    prev = booking.status
    booking.status = BookingStatus.DISPUTED.value
    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=prev,
            to_status=BookingStatus.DISPUTED.value,
            actor_user_id=actor.id,
            notes=f"Dispute opened: {dispute.reason}",
        )
    )

    settlement = await db.scalar(
        select(SettlementRecord).where(SettlementRecord.booking_id == booking.id)
    )
    if settlement is not None and settlement.status == SettlementStatus.SCHEDULED.value:
        settlement.status = SettlementStatus.ON_HOLD_DISPUTE.value

    await db.commit()
    await db.refresh(dispute)
    return dispute


async def list_booking_disputes(
    db: AsyncSession, actor: User, booking_id: uuid.UUID
) -> list[Dispute]:
    await get_authorized_booking(db, actor.id, actor.role, booking_id)
    rows = (
        await db.scalars(
            select(Dispute)
            .where(Dispute.booking_id == booking_id)
            .order_by(Dispute.created_at.desc())
        )
    ).all()
    return list(rows)


async def list_all_disputes(db: AsyncSession, status_filter: str | None = None) -> list[Dispute]:
    stmt = select(Dispute).order_by(Dispute.created_at.desc())
    if status_filter:
        stmt = stmt.where(Dispute.status == status_filter)
    return list((await db.scalars(stmt)).all())


async def resolve_dispute(
    db: AsyncSession,
    admin_user: User,
    dispute_id: uuid.UUID,
    payload: DisputeResolveRequest,
    gateway: PaymentGateway,
    notifications: NotificationSender,
) -> Dispute:
    dispute = await db.get(Dispute, dispute_id)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    if dispute.status not in {DisputeStatus.OPEN.value, DisputeStatus.UNDER_REVIEW.value}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Dispute already resolved with status {dispute.status}",
        )

    booking = await db.get(Booking, dispute.booking_id)
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    settlement = await db.scalar(
        select(SettlementRecord).where(SettlementRecord.booking_id == booking.id)
    )
    now = datetime.now(UTC)

    if payload.resolution == "REFUND_TRADER":
        refund_amount = payload.refund_amount_paise or booking.total_amount_paise
        if refund_amount > booking.total_amount_paise:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Refund amount exceeds booking total",
            )
        paid_order = await db.scalar(
            select(PaymentOrder).where(
                PaymentOrder.booking_id == booking.id,
                PaymentOrder.status == PaymentOrderStatus.PAID.value,
            )
        )
        if paid_order is not None:
            wh = await db.scalar(
                select(WebhookEvent)
                .where(
                    WebhookEvent.event_type.in_(
                        ["payment.captured", "order.paid", "PAYMENT_SUCCESS_WEBHOOK"]
                    )
                )
                .order_by(WebhookEvent.processed_at.desc())
            )
            payment_id = (
                wh.payload_json.get("payload", {})
                .get("payment", {})
                .get("entity", {})
                .get("id")
                if wh
                else None
            ) or paid_order.gateway_order_id

            gw_refund = await gateway.create_refund(
                gateway_payment_id=payment_id,
                amount_paise=refund_amount,
                idempotency_key=f"dispute-refund:{dispute.id}",
            )
            db.add(
                Refund(
                    booking_id=booking.id,
                    payment_order_id=paid_order.id,
                    gateway_refund_id=gw_refund.gateway_refund_id,
                    amount_paise=refund_amount,
                    reason=f"Dispute refund: {payload.resolution_notes.strip()}",
                    status=RefundStatus.PROCESSED.value,
                )
            )
            db.add(
                PaymentLedger(
                    booking_id=booking.id,
                    entry_type=LedgerEntryType.REFUND_DEBIT.value,
                    amount_paise=refund_amount,
                    reference_id=gw_refund.gateway_refund_id,
                    notes=f"Admin dispute refund ({dispute.id})",
                )
            )

        if settlement is not None:
            settlement.status = SettlementStatus.CANCELLED_REFUND.value
        dispute.status = DisputeStatus.RESOLVED_REFUND.value
        dispute.refund_amount_paise = refund_amount

    elif payload.resolution == "RELEASE_PROVIDER":
        if settlement is not None:
            settlement.status = SettlementStatus.RELEASED.value
            settlement.released_at = now
            settlement.payout_reference = f"SETTLE-{booking.booking_code}"
            db.add(
                PaymentLedger(
                    booking_id=booking.id,
                    entry_type=LedgerEntryType.SETTLEMENT_RELEASE.value,
                    amount_paise=settlement.net_payout_paise,
                    reference_id=settlement.payout_reference,
                    notes=f"Escrow released via dispute resolution ({dispute.id})",
                )
            )
        dispute.status = DisputeStatus.RESOLVED_RELEASE.value
        booking.status = BookingStatus.DELIVERED.value
        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=BookingStatus.DISPUTED.value,
                to_status=BookingStatus.DELIVERED.value,
                actor_user_id=admin_user.id,
                notes="Dispute resolved in provider favour; settlement released",
            )
        )

    else:  # REJECT
        if settlement is not None and settlement.status == SettlementStatus.ON_HOLD_DISPUTE.value:
            settlement.status = SettlementStatus.SCHEDULED.value
        dispute.status = DisputeStatus.REJECTED.value
        booking.status = BookingStatus.DELIVERED.value
        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=BookingStatus.DISPUTED.value,
                to_status=BookingStatus.DELIVERED.value,
                actor_user_id=admin_user.id,
                notes="Dispute rejected by admin",
            )
        )

    dispute.resolution_notes = payload.resolution_notes.strip()
    dispute.resolved_by_admin_id = admin_user.id
    dispute.resolved_at = now

    await db.commit()
    await db.refresh(dispute)

    trader = await db.get(User, booking.trader_id)
    contact = (trader.phone or trader.email) if trader else str(booking.trader_id)
    await notifications.send_booking_alert(
        recipient_contact=contact,
        booking_code=booking.booking_code,
        title=f"Dispute {dispute.status}",
        message=dispute.resolution_notes or "Dispute updated by admin",
    )
    return dispute
