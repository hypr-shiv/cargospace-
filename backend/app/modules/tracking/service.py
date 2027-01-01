import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.integrations.base import NotificationSender, ObjectStorage, PresignedUpload
from app.modules.bookings.models import Booking, BookingStatus, BookingStatusHistory
from app.modules.bookings.service import get_participant_booking
from app.modules.capacity.models import (
    AllocationStatus,
    CapacityAllocation,
    CapacityFloorRect,
    CapacityListing,
)
from app.modules.cargo.models import CargoRequirement
from app.modules.fleet.models import TransportAsset
from app.modules.identity.models import User
from app.modules.journeys.models import Journey, JourneyStatus
from app.modules.payments.models import SettlementRecord, SettlementStatus
from app.modules.tracking.models import (
    DeliveryProof,
    MilestoneType,
    PickupVerification,
    ShipmentMilestone,
)
from app.modules.tracking.schemas import (
    DeliveryProofRead,
    DriverFloorSlot,
    DriverJourneyManifest,
    DriverJourneySummary,
    DriverManifestBooking,
    DriverMediaPresignRequest,
    DriverPackageItem,
    MilestoneCreateRequest,
    PickupVerificationRead,
    PickupVerifyRequest,
    PodOtpSentResponse,
    PodSendOtpRequest,
    PodVerifyRequest,
    ShipmentMilestoneRead,
    ShipmentTrackingRead,
)

_OPERATIONAL_BOOKING_STATUSES = {
    BookingStatus.CONFIRMED.value,
    BookingStatus.LOADED.value,
    BookingStatus.IN_TRANSIT.value,
    BookingStatus.DELIVERED.value,
    BookingStatus.DISPUTED.value,
}


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _hash_pod_otp(booking_id: uuid.UUID, otp_code: str) -> str:
    payload = f"{booking_id}:{otp_code.strip()}".encode()
    return hashlib.sha256(payload).hexdigest()


def _mask_contact(contact: str) -> str:
    c = contact.strip()
    if "@" in c:
        name, domain = c.split("@", 1)
        return f"{name[:2]}***@{domain}"
    if len(c) <= 4:
        return "****"
    return f"{'*' * (len(c) - 4)}{c[-4:]}"


async def _presign_photo_urls(
    storage: ObjectStorage | None, keys: list[str]
) -> list[str]:
    if storage is None or not keys:
        return []
    urls: list[str] = []
    for key in keys:
        try:
            urls.append(
                await storage.create_presigned_download(
                    key, expires_seconds=settings.S3_PRESIGN_EXPIRY_SECONDS
                )
            )
        except Exception:
            continue
    return urls


async def _get_assigned_journey(
    db: AsyncSession, driver_user_id: uuid.UUID, journey_id: uuid.UUID
) -> Journey:
    journey = await db.scalar(
        select(Journey).where(
            Journey.id == journey_id,
            Journey.driver_user_id == driver_user_id,
        )
    )
    if journey is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned journey not found",
        )
    return journey


async def presign_driver_media(
    db: AsyncSession,
    driver_user: User,
    payload: DriverMediaPresignRequest,
    storage: ObjectStorage,
) -> PresignedUpload:
    await get_participant_booking(
        db, driver_user.id, driver_user.role, payload.booking_id, allow_driver=True
    )
    safe_name = payload.file_name.replace("/", "_").replace("\\", "_")
    object_key = (
        f"drivers/{driver_user.id}/bookings/{payload.booking_id}/"
        f"{payload.media_type.lower()}-{uuid.uuid4().hex[:8]}-{safe_name}"
    )
    return await storage.create_presigned_upload(
        object_key=object_key,
        content_type=payload.content_type,
        expires_seconds=settings.S3_PRESIGN_EXPIRY_SECONDS,
    )


async def list_driver_journeys(
    db: AsyncSession, driver_user_id: uuid.UUID
) -> list[DriverJourneySummary]:
    journeys = (
        await db.scalars(
            select(Journey)
            .where(Journey.driver_user_id == driver_user_id)
            .order_by(Journey.departure_at.desc())
        )
    ).all()

    summaries: list[DriverJourneySummary] = []
    for journey in journeys:
        asset = await db.get(TransportAsset, journey.asset_id)
        listing_ids = list(
            (
                await db.scalars(
                    select(CapacityListing.id).where(CapacityListing.journey_id == journey.id)
                )
            ).all()
        )
        booking_count = 0
        if listing_ids:
            bookings = (
                await db.scalars(
                    select(Booking.id).where(
                        Booking.listing_id.in_(listing_ids),
                        Booking.status.in_(_OPERATIONAL_BOOKING_STATUSES),
                    )
                )
            ).all()
            booking_count = len(bookings)

        summaries.append(
            DriverJourneySummary(
                journey_id=journey.id,
                origin_name=journey.origin_name,
                destination_name=journey.destination_name,
                departure_at=journey.departure_at,
                estimated_arrival_at=journey.estimated_arrival_at,
                status=JourneyStatus(journey.status),
                vehicle_registration=asset.registration_number if asset else "Assigned Truck",
                vehicle_type=asset.vehicle_type if asset else "OTHER",
                active_booking_count=booking_count,
            )
        )
    return summaries


async def get_driver_journey_manifest(
    db: AsyncSession, driver_user_id: uuid.UUID, journey_id: uuid.UUID
) -> DriverJourneyManifest:
    journey = await _get_assigned_journey(db, driver_user_id, journey_id)
    asset = await db.get(TransportAsset, journey.asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Journey transport asset not found")

    listings = list(
        (
            await db.scalars(
                select(CapacityListing).where(CapacityListing.journey_id == journey.id)
            )
        ).all()
    )
    listing_ids = [lst.id for lst in listings]

    manifest_bookings: list[DriverManifestBooking] = []
    if listing_ids:
        bookings = (
            await db.scalars(
                select(Booking)
                .where(
                    Booking.listing_id.in_(listing_ids),
                    Booking.status.in_(_OPERATIONAL_BOOKING_STATUSES),
                )
                .order_by(Booking.created_at.asc())
            )
        ).all()

        for booking in bookings:
            cargo = await db.scalar(
                select(CargoRequirement)
                .options(selectinload(CargoRequirement.packages))
                .where(CargoRequirement.id == booking.cargo_requirement_id)
            )
            alloc = await db.scalar(
                select(CapacityAllocation).where(
                    CapacityAllocation.booking_id == booking.id,
                    CapacityAllocation.status == AllocationStatus.ACTIVE.value,
                )
            )
            rects = (
                list(
                    (
                        await db.scalars(
                            select(CapacityFloorRect).where(
                                CapacityFloorRect.allocation_id == alloc.id
                            )
                        )
                    ).all()
                )
                if alloc is not None
                else []
            )
            pickup = await db.scalar(
                select(PickupVerification).where(PickupVerification.booking_id == booking.id)
            )
            pod = await db.scalar(
                select(DeliveryProof).where(DeliveryProof.booking_id == booking.id)
            )

            manifest_bookings.append(
                DriverManifestBooking(
                    booking_id=booking.id,
                    booking_code=booking.booking_code,
                    status=BookingStatus(booking.status),
                    pickup_name=cargo.pickup_name if cargo else journey.origin_name,
                    drop_name=cargo.drop_name if cargo else journey.destination_name,
                    cargo_category=cargo.category if cargo else "GENERAL",
                    actual_weight_grams=booking.actual_weight_grams,
                    chargeable_weight_grams=booking.chargeable_weight_grams,
                    pickup_verified=pickup is not None,
                    pod_verified=pod is not None and pod.verified_at is not None,
                    packages=[
                        DriverPackageItem(
                            sku_label=p.sku_label,
                            quantity=p.quantity,
                            length_mm=p.length_mm,
                            width_mm=p.width_mm,
                            height_mm=p.height_mm,
                            weight_grams=p.weight_grams,
                            is_stackable=p.is_stackable,
                        )
                        for p in (cargo.packages if cargo else [])
                    ],
                    floor_slots=[
                        DriverFloorSlot(
                            label=r.label,
                            x_mm=r.x_mm,
                            y_mm=r.y_mm,
                            length_mm=r.length_mm,
                            width_mm=r.width_mm,
                            rotated=r.rotated,
                            is_locked=r.is_locked,
                        )
                        for r in rects
                    ],
                )
            )

    return DriverJourneyManifest(
        journey_id=journey.id,
        origin_name=journey.origin_name,
        destination_name=journey.destination_name,
        departure_at=journey.departure_at,
        estimated_arrival_at=journey.estimated_arrival_at,
        status=JourneyStatus(journey.status),
        vehicle_registration=asset.registration_number,
        vehicle_type=asset.vehicle_type,
        usable_length_mm=asset.internal_length_mm - asset.clearance_mm,
        usable_width_mm=asset.internal_width_mm - asset.clearance_mm,
        usable_height_mm=asset.internal_height_mm,
        bookings=manifest_bookings,
    )


async def verify_booking_pickup(
    db: AsyncSession,
    driver_user: User,
    booking_id: uuid.UUID,
    payload: PickupVerifyRequest,
    notifications: NotificationSender,
    storage: ObjectStorage,
) -> PickupVerificationRead:
    booking = await get_participant_booking(
        db, driver_user.id, driver_user.role, booking_id, allow_driver=True
    )
    if booking.status != BookingStatus.CONFIRMED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot verify pickup for booking in {booking.status} status",
        )

    existing = await db.scalar(
        select(PickupVerification).where(PickupVerification.booking_id == booking.id)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pickup already verified for this booking",
        )

    expected_token = f"CARGOSHARE:LR:{booking.booking_code}:{booking.id}"
    scanned = payload.qr_code.strip()
    if scanned not in {booking.booking_code, expected_token}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Scanned QR token does not match this booking",
        )

    booked = booking.actual_weight_grams
    variance_pct = round(((payload.actual_weight_grams - booked) / booked) * 100.0, 2)
    tolerance_exceeded = abs(variance_pct) > 5.0

    verification = PickupVerification(
        booking_id=booking.id,
        driver_user_id=driver_user.id,
        qr_scanned_code=scanned,
        booked_weight_grams=booked,
        actual_weight_grams=payload.actual_weight_grams,
        weight_variance_pct=variance_pct,
        tolerance_exceeded=tolerance_exceeded,
        photo_keys=payload.photo_keys,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(verification)

    # Lock confirmed 2D floor slots once physically loaded
    alloc = await db.scalar(
        select(CapacityAllocation).where(
            CapacityAllocation.booking_id == booking.id,
            CapacityAllocation.status == AllocationStatus.ACTIVE.value,
        )
    )
    if alloc is not None:
        rects = (
            await db.scalars(
                select(CapacityFloorRect).where(CapacityFloorRect.allocation_id == alloc.id)
            )
        ).all()
        for rect in rects:
            rect.is_locked = True

    listing = await db.get(CapacityListing, booking.listing_id)
    journey = await db.get(Journey, listing.journey_id) if listing else None

    prev_status = booking.status
    booking.status = BookingStatus.LOADED.value
    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=prev_status,
            to_status=BookingStatus.LOADED.value,
            actor_user_id=driver_user.id,
            notes=(
                f"Driver QR pickup verified (scale={payload.actual_weight_grams / 1000:.2f} kg, "
                f"variance={variance_pct:+.2f}%)"
            ),
        )
    )
    db.add(
        ShipmentMilestone(
            booking_id=booking.id,
            milestone_type=MilestoneType.LOADED.value,
            location_name=journey.origin_name if journey else "Origin Hub",
            lat=journey.origin_lat if journey else None,
            lng=journey.origin_lng if journey else None,
            notes=(
                f"Cargo loaded (variance {variance_pct:+.2f}%)"
                + (" - WEIGHT TOLERANCE ALERT" if tolerance_exceeded else "")
            ),
            actor_user_id=driver_user.id,
        )
    )

    await db.commit()
    await db.refresh(verification)

    trader = await db.get(User, booking.trader_id)
    contact = (trader.phone or trader.email) if trader else str(booking.trader_id)
    await notifications.send_booking_alert(
        recipient_contact=contact,
        booking_code=booking.booking_code,
        title="Cargo Loaded onto Vehicle",
        message=(
            f"Booking {booking.booking_code} is LOADED "
            f"(scale {payload.actual_weight_grams / 1000:.2f} kg)."
        ),
    )

    out = PickupVerificationRead.model_validate(verification)
    out.photo_urls = await _presign_photo_urls(storage, out.photo_keys)
    return out


async def record_shipment_milestone(
    db: AsyncSession,
    actor_user: User,
    booking_id: uuid.UUID,
    payload: MilestoneCreateRequest,
) -> ShipmentMilestoneRead:
    booking = await get_participant_booking(
        db, actor_user.id, actor_user.role, booking_id, allow_driver=True
    )
    if booking.status not in {
        BookingStatus.LOADED.value,
        BookingStatus.IN_TRANSIT.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot add transit milestone while booking is {booking.status}",
        )

    milestone = ShipmentMilestone(
        booking_id=booking.id,
        milestone_type=payload.milestone_type.value,
        location_name=payload.location_name.strip(),
        lat=payload.lat,
        lng=payload.lng,
        notes=payload.notes.strip() if payload.notes else None,
        actor_user_id=actor_user.id,
    )
    db.add(milestone)

    transit_types = {
        MilestoneType.DISPATCHED.value,
        MilestoneType.IN_TRANSIT.value,
        MilestoneType.CHECKPOINT.value,
        MilestoneType.ARRIVED_HUB.value,
        MilestoneType.OUT_FOR_DELIVERY.value,
    }
    if (
        booking.status == BookingStatus.LOADED.value
        and payload.milestone_type.value in transit_types
    ):
        booking.status = BookingStatus.IN_TRANSIT.value
        db.add(
            BookingStatusHistory(
                booking_id=booking.id,
                from_status=BookingStatus.LOADED.value,
                to_status=BookingStatus.IN_TRANSIT.value,
                actor_user_id=actor_user.id,
                notes=(
                    f"Milestone {payload.milestone_type.value} "
                    f"at {payload.location_name.strip()}"
                ),
            )
        )
        listing = await db.get(CapacityListing, booking.listing_id)
        if listing is not None:
            journey = await db.get(Journey, listing.journey_id)
            if journey is not None and journey.status == JourneyStatus.SCHEDULED.value:
                journey.status = JourneyStatus.IN_TRANSIT.value

    await db.commit()
    await db.refresh(milestone)
    return ShipmentMilestoneRead.model_validate(milestone)


async def send_pod_otp(
    db: AsyncSession,
    actor_user: User,
    booking_id: uuid.UUID,
    payload: PodSendOtpRequest,
    notifications: NotificationSender,
) -> PodOtpSentResponse:
    booking = await get_participant_booking(
        db, actor_user.id, actor_user.role, booking_id, allow_driver=True
    )
    if booking.status not in {BookingStatus.LOADED.value, BookingStatus.IN_TRANSIT.value}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot send POD OTP while booking is {booking.status}",
        )

    trader = await db.get(User, booking.trader_id)
    contact = payload.recipient_phone or (
        (trader.phone or trader.email) if trader else str(booking.trader_id)
    )
    recipient_name = payload.recipient_name or (trader.full_name if trader else None) or "Recipient"

    otp_code = f"{secrets.randbelow(900_000) + 100_000:06d}"
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=15)
    otp_hash = _hash_pod_otp(booking.id, otp_code)

    proof = await db.scalar(select(DeliveryProof).where(DeliveryProof.booking_id == booking.id))
    if proof is not None and proof.verified_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Delivery proof has already been verified",
        )

    if proof is None:
        proof = DeliveryProof(
            booking_id=booking.id,
            recipient_name=recipient_name,
            recipient_phone=contact,
            otp_hash=otp_hash,
            otp_expires_at=expires_at,
            otp_sent_at=now,
            otp_attempts=0,
            pod_photo_keys=[],
            driver_user_id=actor_user.id,
        )
        db.add(proof)
    else:
        proof.recipient_name = recipient_name
        proof.recipient_phone = contact
        proof.otp_hash = otp_hash
        proof.otp_expires_at = expires_at
        proof.otp_sent_at = now
        proof.otp_attempts = 0
        proof.driver_user_id = actor_user.id

    await db.commit()
    await notifications.send_pod_otp(
        recipient_contact=contact,
        booking_code=booking.booking_code,
        otp_code=otp_code,
    )

    return PodOtpSentResponse(
        booking_id=booking.id,
        masked_contact=_mask_contact(contact),
        expires_at=expires_at,
        dev_otp_preview=otp_code if settings.APP_ENV != "production" else None,
    )


async def verify_pod_otp(
    db: AsyncSession,
    actor_user: User,
    booking_id: uuid.UUID,
    payload: PodVerifyRequest,
    notifications: NotificationSender,
    storage: ObjectStorage,
) -> DeliveryProofRead:
    booking = await get_participant_booking(
        db, actor_user.id, actor_user.role, booking_id, allow_driver=True
    )
    if booking.status not in {BookingStatus.LOADED.value, BookingStatus.IN_TRANSIT.value}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot verify POD while booking is {booking.status}",
        )

    proof = await db.scalar(select(DeliveryProof).where(DeliveryProof.booking_id == booking.id))
    if proof is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Send POD OTP before attempting verification",
        )
    if proof.verified_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Delivery proof already verified",
        )

    now = datetime.now(UTC)
    if _as_utc(proof.otp_expires_at) < now:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="POD OTP expired; request a new OTP",
        )

    proof.otp_attempts += 1
    if proof.otp_hash != _hash_pod_otp(booking.id, payload.otp_code):
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid POD OTP code",
        )

    if payload.recipient_name:
        proof.recipient_name = payload.recipient_name.strip()
    proof.verified_at = now
    proof.pod_photo_keys = payload.pod_photo_keys
    proof.driver_user_id = actor_user.id
    proof.notes = payload.notes.strip() if payload.notes else None

    listing = await db.get(CapacityListing, booking.listing_id)
    journey = await db.get(Journey, listing.journey_id) if listing else None

    prev_status = booking.status
    booking.status = BookingStatus.DELIVERED.value
    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=prev_status,
            to_status=BookingStatus.DELIVERED.value,
            actor_user_id=actor_user.id,
            notes=f"OTP Proof of Delivery verified (recipient: {proof.recipient_name})",
        )
    )
    db.add(
        ShipmentMilestone(
            booking_id=booking.id,
            milestone_type=MilestoneType.DELIVERED.value,
            location_name=journey.destination_name if journey else "Destination",
            lat=journey.destination_lat if journey else None,
            lng=journey.destination_lng if journey else None,
            notes="Delivered with OTP verification",
            actor_user_id=actor_user.id,
        )
    )

    existing_settlement = await db.scalar(
        select(SettlementRecord).where(SettlementRecord.booking_id == booking.id)
    )
    if existing_settlement is None:
        fee_paise = (booking.total_amount_paise * settings.PLATFORM_FEE_BPS) // 10_000
        net_paise = booking.total_amount_paise - fee_paise
        db.add(
            SettlementRecord(
                booking_id=booking.id,
                provider_id=booking.provider_id,
                gross_amount_paise=booking.total_amount_paise,
                platform_fee_paise=fee_paise,
                net_payout_paise=net_paise,
                status=SettlementStatus.SCHEDULED.value,
                scheduled_for=now + timedelta(days=1),
            )
        )

    await db.commit()
    await db.refresh(proof)

    trader = await db.get(User, booking.trader_id)
    contact = (trader.phone or trader.email) if trader else str(booking.trader_id)
    await notifications.send_booking_alert(
        recipient_contact=contact,
        booking_code=booking.booking_code,
        title="Shipment Delivered",
        message=f"Booking {booking.booking_code} delivered & signed by {proof.recipient_name}.",
    )

    out = DeliveryProofRead.model_validate(proof)
    out.pod_photo_urls = await _presign_photo_urls(storage, out.pod_photo_keys)
    return out


async def get_shipment_tracking(
    db: AsyncSession,
    actor_user: User,
    booking_id: uuid.UUID,
    storage: ObjectStorage,
) -> ShipmentTrackingRead:
    booking = await get_participant_booking(
        db, actor_user.id, actor_user.role, booking_id, allow_driver=True
    )
    listing = await db.get(CapacityListing, booking.listing_id)
    journey = await db.get(Journey, listing.journey_id) if listing else None
    asset = await db.get(TransportAsset, listing.asset_id) if listing else None
    cargo = await db.get(CargoRequirement, booking.cargo_requirement_id)

    pickup = await db.scalar(
        select(PickupVerification).where(PickupVerification.booking_id == booking.id)
    )
    milestones = (
        await db.scalars(
            select(ShipmentMilestone)
            .where(ShipmentMilestone.booking_id == booking.id)
            .order_by(ShipmentMilestone.recorded_at.asc())
        )
    ).all()
    proof = await db.scalar(
        select(DeliveryProof).where(DeliveryProof.booking_id == booking.id)
    )
    settlement = (
        await db.scalar(
            select(SettlementRecord).where(SettlementRecord.booking_id == booking.id)
        )
        if actor_user.role != "DRIVER"
        else None
    )

    pickup_read = None
    if pickup is not None:
        pickup_read = PickupVerificationRead.model_validate(pickup)
        pickup_read.photo_urls = await _presign_photo_urls(storage, pickup_read.photo_keys)

    proof_read = None
    if proof is not None:
        proof_read = DeliveryProofRead.model_validate(proof)
        proof_read.pod_photo_urls = await _presign_photo_urls(storage, proof_read.pod_photo_keys)

    return ShipmentTrackingRead(
        booking_id=booking.id,
        booking_code=booking.booking_code,
        status=BookingStatus(booking.status),
        origin_name=(
            cargo.pickup_name if cargo else (journey.origin_name if journey else "")
        ),
        destination_name=(
            cargo.drop_name if cargo else (journey.destination_name if journey else "")
        ),
        vehicle_registration=asset.registration_number if asset else "Assigned Truck",
        lr_available=bool(booking.lr_object_key) and actor_user.role != "DRIVER",
        pickup_verification=pickup_read,
        milestones=[ShipmentMilestoneRead.model_validate(m) for m in milestones],
        delivery_proof=proof_read,
        settlement_status=settlement.status if settlement else None,
    )
