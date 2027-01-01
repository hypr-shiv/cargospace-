import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.integrations.base import (
    ComplianceProvider,
    GeneratedLrDocument,
    NotificationSender,
    ObjectStorage,
)
from app.integrations.factory import (
    get_compliance_provider,
    get_notification_sender,
    get_object_storage,
)
from app.modules.bookings.models import Booking
from app.modules.capacity.models import CapacityListing
from app.modules.cargo.models import CargoRequirement
from app.modules.fleet.models import TransportAsset
from app.modules.identity.models import User
from app.modules.journeys.models import Journey
from app.modules.providers.models import ProviderProfile

logger = logging.getLogger("cargoshare.lr_jobs")


async def build_booking_lr_document(
    db: AsyncSession,
    booking: Booking,
    compliance: ComplianceProvider,
) -> GeneratedLrDocument:
    listing = await db.get(CapacityListing, booking.listing_id)
    journey = await db.get(Journey, listing.journey_id) if listing else None
    asset = await db.get(TransportAsset, listing.asset_id) if listing else None
    provider = await db.get(ProviderProfile, booking.provider_id)
    cargo = await db.get(CargoRequirement, booking.cargo_requirement_id)

    return compliance.generate_lr_pdf(
        booking_id=str(booking.id),
        booking_code=booking.booking_code,
        origin_name=journey.origin_name if journey else "Origin",
        destination_name=journey.destination_name if journey else "Destination",
        provider_name=provider.business_name if provider else "Verified Provider",
        vehicle_registration=asset.registration_number if asset else "Assigned Truck",
        cargo_category=cargo.category if cargo else "GENERAL",
        actual_weight_grams=booking.actual_weight_grams,
        chargeable_weight_grams=booking.chargeable_weight_grams,
        total_amount_paise=booking.total_amount_paise,
    )


async def generate_and_store_booking_lr(
    db: AsyncSession,
    booking: Booking,
    compliance: ComplianceProvider,
    storage: ObjectStorage,
    notifications: NotificationSender | None = None,
) -> GeneratedLrDocument:
    doc = await build_booking_lr_document(db, booking, compliance)
    try:
        await storage.put_bytes(doc.object_key, doc.pdf_bytes, "application/pdf")
    except Exception as exc:
        logger.warning("Could not upload LR PDF to S3 (%s); key still recorded", exc)

    if booking.lr_object_key != doc.object_key:
        booking.lr_object_key = doc.object_key
        await db.commit()

    if notifications is not None:
        trader = await db.get(User, booking.trader_id)
        contact = (trader.phone or trader.email) if trader else str(booking.trader_id)
        await notifications.send_booking_alert(
            recipient_contact=contact,
            booking_code=booking.booking_code,
            title="Booking Confirmed & Digital LR Ready",
            message=(
                f"Booking {booking.booking_code} is CONFIRMED. "
                f"Present QR token {doc.qr_payload} at loading."
            ),
        )
    return doc


async def generate_lr_document_job(ctx, booking_id: str) -> str | None:
    async with AsyncSessionLocal() as db:
        booking = await db.get(Booking, uuid.UUID(booking_id))
        if booking is None:
            return None
        doc = await generate_and_store_booking_lr(
            db=db,
            booking=booking,
            compliance=get_compliance_provider(),
            storage=get_object_storage(),
            notifications=get_notification_sender(),
        )
        return doc.object_key
