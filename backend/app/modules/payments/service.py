import json
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.integrations.base import (
    ComplianceProvider,
    NotificationSender,
    ObjectStorage,
    PaymentGateway,
)
from app.modules.bookings.models import Booking, BookingStatus, BookingStatusHistory
from app.modules.bookings.service import (
    get_authorized_booking,
    load_active_floor_rects,
    lock_listing_context,
)
from app.modules.capacity.models import (
    AllocationStatus,
    AllocationType,
    CapacityAllocation,
    CapacityFloorRect,
    CapacityListing,
)
from app.modules.capacity.packing.floor_2d import pack_floor_2d
from app.modules.capacity.packing.schemas import PackageSpec, VehicleBoxSpec
from app.modules.cargo.service import get_owned_cargo_requirement
from app.modules.payments.models import (
    LedgerEntryType,
    PaymentLedger,
    PaymentOrder,
    PaymentOrderStatus,
    Refund,
    RefundStatus,
    WebhookEvent,
)
from app.modules.payments.schemas import PaymentOrderRead, WebhookAckResponse
from app.workers.lr_jobs import generate_and_store_booking_lr


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _record_confirmed_ledger(
    db: AsyncSession,
    booking_id: uuid.UUID,
    amount_paise: int,
    payment_ref: str,
) -> None:
    fee_paise = (amount_paise * settings.PLATFORM_FEE_BPS) // 10_000
    provider_paise = amount_paise - fee_paise
    db.add_all(
        [
            PaymentLedger(
                booking_id=booking_id,
                entry_type=LedgerEntryType.ESCROW_CREDIT.value,
                amount_paise=amount_paise,
                reference_id=payment_ref,
                notes="Payment captured into platform escrow",
            ),
            PaymentLedger(
                booking_id=booking_id,
                entry_type=LedgerEntryType.PLATFORM_FEE.value,
                amount_paise=fee_paise,
                reference_id=payment_ref,
                notes=f"Platform commission ({settings.PLATFORM_FEE_BPS} bps)",
            ),
            PaymentLedger(
                booking_id=booking_id,
                entry_type=LedgerEntryType.PROVIDER_PAYABLE.value,
                amount_paise=provider_paise,
                reference_id=payment_ref,
                notes="Payable to provider after verified POD",
            ),
        ]
    )


async def create_payment_order_for_booking(
    db: AsyncSession,
    trader_id: uuid.UUID,
    booking_id: uuid.UUID,
    gateway: PaymentGateway,
) -> PaymentOrderRead:
    booking = await get_authorized_booking(db, trader_id, "TRADER", booking_id)
    if booking.status not in {
        BookingStatus.RESERVED.value,
        BookingStatus.PAYMENT_PENDING.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot pay for booking in {booking.status} status",
        )

    now = datetime.now(UTC)
    if booking.hold_expires_at is None or _as_utc(booking.hold_expires_at) <= now + timedelta(
        seconds=30
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Hold has expired or is about to expire; reserve again",
        )

    expire_at = _as_utc(booking.hold_expires_at)
    # External gateway call runs strictly outside DB row locks
    gw_order = await gateway.create_order(
        amount_paise=booking.total_amount_paise,
        receipt=booking.booking_code,
        expire_by_epoch=int(expire_at.timestamp()),
        notes={"booking_id": str(booking.id), "booking_code": booking.booking_code},
    )

    order = PaymentOrder(
        booking_id=booking.id,
        gateway_provider=gw_order.gateway_provider,
        gateway_order_id=gw_order.gateway_order_id,
        amount_paise=gw_order.amount_paise,
        currency=gw_order.currency,
        status=PaymentOrderStatus.CREATED.value,
        expire_by=expire_at,
    )
    db.add(order)

    if booking.status != BookingStatus.PAYMENT_PENDING.value:
        prev = booking.status
        booking.status = BookingStatus.PAYMENT_PENDING.value
        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=prev,
                to_status=BookingStatus.PAYMENT_PENDING.value,
                actor_user_id=trader_id,
                notes=f"Payment order {gw_order.gateway_order_id} created",
            )
        )

    await db.commit()
    await db.refresh(order)

    result = PaymentOrderRead.model_validate(order)
    result.checkout_key = gw_order.checkout_key
    return result


async def process_payment_webhook(
    db: AsyncSession,
    raw_body: bytes,
    signature: str,
    gateway: PaymentGateway,
    compliance: ComplianceProvider | None = None,
    storage: ObjectStorage | None = None,
    notifications: NotificationSender | None = None,
) -> WebhookAckResponse:
    if not signature or not gateway.verify_webhook_signature(raw_body, signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Malformed webhook JSON") from exc

    parsed = gateway.parse_webhook_event(payload)

    db.add(
        WebhookEvent(
            gateway_provider=gateway.provider_name,
            event_id=parsed.event_id,
            event_type=parsed.event_type,
            payload_json=payload,
        )
    )
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        return WebhookAckResponse(status="duplicate_ignored")

    order = await db.scalar(
        select(PaymentOrder).where(PaymentOrder.gateway_order_id == parsed.gateway_order_id)
    )
    if order is None:
        await db.commit()
        return WebhookAckResponse(status="order_not_found_ignored")

    if parsed.event_type not in {
        "payment.captured",
        "order.paid",
        "PAYMENT_SUCCESS_WEBHOOK",
    }:
        await db.commit()
        return WebhookAckResponse(status="event_recorded")

    booking_ref = await db.get(Booking, order.booking_id)
    if booking_ref is None:
        await db.commit()
        return WebhookAckResponse(status="booking_missing")

    needs_auto_refund = False
    async with lock_listing_context(db, booking_ref.listing_id):
        booking = await db.scalar(
            select(Booking).where(Booking.id == booking_ref.id).with_for_update()
        )
        listing = await db.scalar(
            select(CapacityListing)
            .where(CapacityListing.id == booking_ref.listing_id)
            .with_for_update()
        )
        assert booking is not None and listing is not None

        if booking.status == BookingStatus.CONFIRMED.value:
            await db.commit()
            return WebhookAckResponse(
                status="already_confirmed",
                booking_id=booking.id,
                booking_status=booking.status,
            )

        now = datetime.now(UTC)
        order.status = PaymentOrderStatus.PAID.value
        hold_alloc = await db.scalar(
            select(CapacityAllocation).where(
                CapacityAllocation.booking_id == booking.id,
                CapacityAllocation.status == AllocationStatus.ACTIVE.value,
            )
        )

        # Case A: Active unexpired HOLD
        if (
            hold_alloc is not None
            and (hold_alloc.expires_at is None or _as_utc(hold_alloc.expires_at) > now)
        ):
            prev = booking.status
            hold_alloc.allocation_type = AllocationType.CONFIRMED.value
            hold_alloc.expires_at = None
            booking.status = BookingStatus.CONFIRMED.value
            booking.hold_expires_at = None
            db.add(
                BookingStatusHistory(
                    booking_id=booking.id,
                    from_status=prev,
                    to_status=BookingStatus.CONFIRMED.value,
                    notes=f"Payment captured ({parsed.gateway_payment_id})",
                )
            )
            _record_confirmed_ledger(
                db, booking.id, order.amount_paise, parsed.gateway_payment_id
            )
            await db.commit()
            if compliance is not None and storage is not None:
                await generate_and_store_booking_lr(
                    db=db,
                    booking=booking,
                    compliance=compliance,
                    storage=storage,
                    notifications=notifications,
                )
            return WebhookAckResponse(
                status="confirmed",
                booking_id=booking.id,
                booking_status=booking.status,
            )

        # Case B: Hold expired before delayed webhook arrived -> check if space is still free
        cargo = await get_owned_cargo_requirement(
            db, booking.trader_id, booking.cargo_requirement_id
        )
        active_rects = await load_active_floor_rects(db, listing.id, now)
        pkg_specs = [
            PackageSpec(
                sku_label=p.sku_label,
                length_mm=p.length_mm,
                width_mm=p.width_mm,
                height_mm=p.height_mm,
                weight_grams=p.weight_grams,
                quantity=p.quantity,
                is_stackable=p.is_stackable,
                can_rotate=p.can_rotate,
                max_stack_layers=p.max_stack_layers,
            )
            for p in cargo.packages
        ]
        box = VehicleBoxSpec(
            usable_length_mm=listing.usable_length_mm,
            usable_width_mm=listing.usable_width_mm,
            usable_height_mm=listing.usable_height_mm,
            door_width_mm=listing.door_width_mm,
            door_height_mm=listing.door_height_mm,
            clearance_mm=listing.clearance_mm,
            usable_weight_grams=listing.usable_weight_grams,
            allocated_weight_grams=listing.allocated_weight_grams,
        )
        outcome = pack_floor_2d(box, active_rects, pkg_specs)

        if outcome.feasible:
            prev = booking.status
            if outcome.used_repack:
                for rect_id_str, repacked in outcome.repacked_existing.items():
                    rect_row = await db.get(CapacityFloorRect, uuid.UUID(rect_id_str))
                    if rect_row is not None:
                        rect_row.x_mm = repacked.x_mm
                        rect_row.y_mm = repacked.y_mm
                        rect_row.length_mm = repacked.length_mm
                        rect_row.width_mm = repacked.width_mm
                        rect_row.rotated = repacked.rotated

            new_area = sum(r.length_mm * r.width_mm for r in outcome.new_rects)
            alloc = CapacityAllocation(
                listing_id=listing.id,
                booking_id=booking.id,
                allocation_type=AllocationType.CONFIRMED.value,
                status=AllocationStatus.ACTIVE.value,
                weight_grams=cargo.total_weight_grams,
                floor_area_mm2=new_area,
                expires_at=None,
            )
            db.add(alloc)
            await db.flush()

            for rect in outcome.new_rects:
                db.add(
                    CapacityFloorRect(
                        listing_id=listing.id,
                        allocation_id=alloc.id,
                        label=rect.label,
                        x_mm=rect.x_mm,
                        y_mm=rect.y_mm,
                        length_mm=rect.length_mm,
                        width_mm=rect.width_mm,
                        used_height_mm=rect.used_height_mm,
                        rotated=rect.rotated,
                        is_locked=False,
                    )
                )

            listing.allocated_weight_grams += cargo.total_weight_grams
            listing.allocated_floor_area_mm2 += new_area
            booking.status = BookingStatus.CONFIRMED.value
            booking.hold_expires_at = None
            db.add(
                BookingStatusHistory(
                    booking_id=booking.id,
                    from_status=prev,
                    to_status=BookingStatus.CONFIRMED.value,
                    notes="Late webhook re-acquired free capacity and confirmed",
                )
            )
            _record_confirmed_ledger(
                db, booking.id, order.amount_paise, parsed.gateway_payment_id
            )
            await db.commit()
            if compliance is not None and storage is not None:
                await generate_and_store_booking_lr(
                    db=db,
                    booking=booking,
                    compliance=compliance,
                    storage=storage,
                    notifications=notifications,
                )
            return WebhookAckResponse(
                status="confirmed_after_expiry",
                booking_id=booking.id,
                booking_status=booking.status,
            )

        # Space already taken -> transition to EXPIRED_REFUND_PENDING & refund outside lock
        prev = booking.status
        booking.status = BookingStatus.EXPIRED_REFUND_PENDING.value
        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=prev,
                to_status=BookingStatus.EXPIRED_REFUND_PENDING.value,
                notes="Late webhook after hold expiry and space taken; triggering auto-refund",
            )
        )
        await db.commit()
        needs_auto_refund = True

    if needs_auto_refund:
        gw_refund = await gateway.create_refund(
            gateway_payment_id=parsed.gateway_payment_id,
            amount_paise=order.amount_paise,
            idempotency_key=f"auto-refund:{booking_ref.id}",
        )
        db.add(
            Refund(
                booking_id=booking_ref.id,
                payment_order_id=order.id,
                gateway_refund_id=gw_refund.gateway_refund_id,
                amount_paise=order.amount_paise,
                reason="Auto-refund: capacity claimed after hold expiry",
                status=RefundStatus.PROCESSED.value,
            )
        )
        db.add(
            PaymentLedger(
                booking_id=booking_ref.id,
                entry_type=LedgerEntryType.REFUND_DEBIT.value,
                amount_paise=order.amount_paise,
                reference_id=gw_refund.gateway_refund_id,
                notes="Automated late-webhook refund",
            )
        )
        await db.commit()
        return WebhookAckResponse(
            status="auto_refunded",
            booking_id=booking_ref.id,
            booking_status=BookingStatus.EXPIRED_REFUND_PENDING.value,
        )

    return WebhookAckResponse(status="processed")
