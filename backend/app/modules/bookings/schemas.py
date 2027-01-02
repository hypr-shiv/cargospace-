import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.bookings.models import BookingStatus


class HoldCreateRequest(BaseModel):
    listing_id: uuid.UUID
    cargo_requirement_id: uuid.UUID


class BookingLrResponse(BaseModel):
    booking_id: uuid.UUID
    booking_code: str
    qr_payload: str
    lr_object_key: str
    download_url: str | None = None
    pdf_path: str


class EwayBillValidateRequest(BaseModel):
    declared_value_paise: int
    eway_bill_number: str | None = None


class EwayBillValidateResponse(BaseModel):
    booking_id: uuid.UUID
    required: bool
    valid: bool
    eway_bill_number: str | None
    message: str


class InsuranceQuoteRequest(BaseModel):
    declared_value_paise: int


class InsuranceQuoteResponse(BaseModel):
    booking_id: uuid.UUID
    provider_name: str
    declared_value_paise: int
    premium_paise: int
    coverage_paise: int
    policy_reference: str | None = None


class BookingStatusHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_status: str | None
    to_status: BookingStatus
    notes: str | None
    created_at: datetime


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_code: str
    trader_id: uuid.UUID
    provider_id: uuid.UUID
    listing_id: uuid.UUID
    cargo_requirement_id: uuid.UUID
    status: BookingStatus
    actual_weight_grams: int
    chargeable_weight_grams: int
    total_amount_paise: int
    hold_expires_at: datetime | None
    lr_object_key: str | None = None
    created_at: datetime
    history: list[BookingStatusHistoryRead] = []
