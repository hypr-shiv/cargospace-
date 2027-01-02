import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.integrations.base import (
    ComplianceProvider,
    EwayBillProvider,
    InsuranceProvider,
    ObjectStorage,
)
from app.integrations.factory import (
    get_compliance_provider,
    get_eway_bill_provider,
    get_insurance_provider,
    get_object_storage,
)
from app.modules.bookings.models import BookingStatus
from app.modules.bookings.schemas import (
    BookingLrResponse,
    BookingRead,
    EwayBillValidateRequest,
    EwayBillValidateResponse,
    HoldCreateRequest,
    InsuranceQuoteRequest,
    InsuranceQuoteResponse,
)
from app.modules.bookings.service import (
    cancel_booking_hold,
    create_capacity_hold,
    get_authorized_booking,
    list_user_bookings,
)
from app.modules.capacity.models import CapacityListing
from app.modules.cargo.models import CargoRequirement
from app.modules.identity.models import User
from app.modules.journeys.models import Journey
from app.workers.lr_jobs import build_booking_lr_document, generate_and_store_booking_lr

router = APIRouter(prefix="/bookings", tags=["Bookings & Holds"])


@router.post("/holds", response_model=BookingRead, status_code=status.HTTP_201_CREATED)
async def create_hold(
    payload: HoldCreateRequest,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> BookingRead:
    booking = await create_capacity_hold(db, user.id, payload, idempotency_key)
    return BookingRead.model_validate(booking)


@router.get("", response_model=list[BookingRead])
async def list_bookings(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[BookingRead]:
    items = await list_user_bookings(db, user.id, user.role)
    return [BookingRead.model_validate(b) for b in items]


@router.get("/{booking_id}", response_model=BookingRead)
async def get_booking(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BookingRead:
    booking = await get_authorized_booking(db, user.id, user.role, booking_id)
    return BookingRead.model_validate(booking)


@router.post("/{booking_id}/cancel", response_model=BookingRead)
async def cancel_booking(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BookingRead:
    booking = await cancel_booking_hold(db, user.id, user.role, booking_id)
    return BookingRead.model_validate(booking)


_LR_ELIGIBLE = {
    BookingStatus.CONFIRMED.value,
    BookingStatus.LOADED.value,
    BookingStatus.IN_TRANSIT.value,
    BookingStatus.DELIVERED.value,
    BookingStatus.DISPUTED.value,
}


@router.get("/{booking_id}/lr", response_model=BookingLrResponse)
async def get_booking_lr(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(require_roles("TRADER", "PROVIDER", "ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    compliance: Annotated[ComplianceProvider, Depends(get_compliance_provider)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
) -> BookingLrResponse:
    booking = await get_authorized_booking(db, user.id, user.role, booking_id)
    if booking.status not in _LR_ELIGIBLE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Digital LR unavailable while booking is {booking.status}",
        )
    doc = await generate_and_store_booking_lr(
        db=db,
        booking=booking,
        compliance=compliance,
        storage=storage,
        notifications=None,
    )
    download_url: str | None = None
    try:
        download_url = await storage.create_presigned_download(
            doc.object_key, expires_seconds=settings.S3_PRESIGN_EXPIRY_SECONDS
        )
    except Exception:
        download_url = None
    return BookingLrResponse(
        booking_id=booking.id,
        booking_code=booking.booking_code,
        qr_payload=doc.qr_payload,
        lr_object_key=doc.object_key,
        download_url=download_url,
        pdf_path=f"{settings.API_V1_PREFIX}/bookings/{booking.id}/lr/pdf",
    )


@router.get("/{booking_id}/lr/pdf")
async def download_booking_lr_pdf(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(require_roles("TRADER", "PROVIDER", "ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    compliance: Annotated[ComplianceProvider, Depends(get_compliance_provider)],
) -> Response:
    booking = await get_authorized_booking(db, user.id, user.role, booking_id)
    if booking.status not in _LR_ELIGIBLE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Digital LR unavailable while booking is {booking.status}",
        )
    doc = await build_booking_lr_document(db, booking, compliance)
    return Response(
        content=doc.pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="lr-{booking.booking_code}.pdf"'},
    )


@router.post("/{booking_id}/eway-bill/validate", response_model=EwayBillValidateResponse)
async def validate_booking_eway_bill(
    booking_id: uuid.UUID,
    payload: EwayBillValidateRequest,
    user: Annotated[User, Depends(require_roles("TRADER", "PROVIDER", "ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    eway_provider: Annotated[EwayBillProvider, Depends(get_eway_bill_provider)],
) -> EwayBillValidateResponse:
    booking = await get_authorized_booking(db, user.id, user.role, booking_id)
    listing = await db.get(CapacityListing, booking.listing_id)
    journey = await db.get(Journey, listing.journey_id) if listing else None
    result = await eway_provider.validate_eway_bill(
        declared_value_paise=payload.declared_value_paise,
        eway_bill_number=payload.eway_bill_number,
        origin_name=journey.origin_name if journey else "Origin",
        destination_name=journey.destination_name if journey else "Destination",
    )
    return EwayBillValidateResponse(
        booking_id=booking.id,
        required=result.required,
        valid=result.valid,
        eway_bill_number=result.eway_bill_number,
        message=result.message,
    )


@router.post("/{booking_id}/insurance-quote", response_model=InsuranceQuoteResponse)
async def get_booking_insurance_quote(
    booking_id: uuid.UUID,
    payload: InsuranceQuoteRequest,
    user: Annotated[User, Depends(require_roles("TRADER", "PROVIDER", "ADMIN"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    insurance_provider: Annotated[InsuranceProvider, Depends(get_insurance_provider)],
) -> InsuranceQuoteResponse:
    booking = await get_authorized_booking(db, user.id, user.role, booking_id)
    cargo = await db.get(CargoRequirement, booking.cargo_requirement_id)
    quote = await insurance_provider.quote_coverage(
        booking_code=booking.booking_code,
        declared_value_paise=payload.declared_value_paise,
        cargo_category=cargo.category if cargo else "GENERAL",
    )
    return InsuranceQuoteResponse(
        booking_id=booking.id,
        provider_name=quote.provider_name,
        declared_value_paise=quote.declared_value_paise,
        premium_paise=quote.premium_paise,
        coverage_paise=quote.coverage_paise,
        policy_reference=quote.policy_reference,
    )
