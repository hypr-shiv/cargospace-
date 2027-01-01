import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.bookings.models import BookingStatus
from app.modules.journeys.models import JourneyStatus
from app.modules.tracking.models import MilestoneType


class DriverMediaPresignRequest(BaseModel):
    media_type: Literal["PICKUP_PHOTO", "POD_PHOTO"]
    booking_id: uuid.UUID
    file_name: str = Field(min_length=1, max_length=255)
    content_type: Literal["image/jpeg", "image/png", "image/webp"] = "image/jpeg"


class DriverMediaPresignResponse(BaseModel):
    upload_url: str
    object_key: str
    expires_in_seconds: int


class DriverJourneySummary(BaseModel):
    journey_id: uuid.UUID
    origin_name: str
    destination_name: str
    departure_at: datetime
    estimated_arrival_at: datetime
    status: JourneyStatus
    vehicle_registration: str
    vehicle_type: str
    active_booking_count: int


class DriverFloorSlot(BaseModel):
    label: str
    x_mm: int
    y_mm: int
    length_mm: int
    width_mm: int
    rotated: bool
    is_locked: bool


class DriverPackageItem(BaseModel):
    sku_label: str
    quantity: int
    length_mm: int
    width_mm: int
    height_mm: int
    weight_grams: int
    is_stackable: bool


class DriverManifestBooking(BaseModel):
    """Driver-safe booking stop summary; strictly omits all revenue/pricing fields."""

    booking_id: uuid.UUID
    booking_code: str
    status: BookingStatus
    pickup_name: str
    drop_name: str
    cargo_category: str
    actual_weight_grams: int
    chargeable_weight_grams: int
    pickup_verified: bool
    pod_verified: bool
    packages: list[DriverPackageItem]
    floor_slots: list[DriverFloorSlot]


class DriverJourneyManifest(BaseModel):
    """Offline-cacheable driver loading plan without any financial fields."""

    journey_id: uuid.UUID
    origin_name: str
    destination_name: str
    departure_at: datetime
    estimated_arrival_at: datetime
    status: JourneyStatus
    vehicle_registration: str
    vehicle_type: str
    usable_length_mm: int
    usable_width_mm: int
    usable_height_mm: int
    bookings: list[DriverManifestBooking]


class PickupVerifyRequest(BaseModel):
    qr_code: str = Field(min_length=4, max_length=128)
    actual_weight_grams: int = Field(gt=0, le=100_000_000)
    photo_keys: list[str] = Field(default_factory=list, max_length=6)
    notes: str | None = Field(default=None, max_length=500)


class PickupVerificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    driver_user_id: uuid.UUID
    qr_scanned_code: str
    booked_weight_grams: int
    actual_weight_grams: int
    weight_variance_pct: float
    tolerance_exceeded: bool
    photo_keys: list[str]
    photo_urls: list[str] = []
    notes: str | None
    verified_at: datetime


class MilestoneCreateRequest(BaseModel):
    milestone_type: MilestoneType
    location_name: str = Field(min_length=2, max_length=255)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    notes: str | None = Field(default=None, max_length=500)


class ShipmentMilestoneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    milestone_type: MilestoneType
    location_name: str
    lat: float | None
    lng: float | None
    notes: str | None
    recorded_at: datetime


class PodSendOtpRequest(BaseModel):
    recipient_name: str | None = Field(default=None, min_length=2, max_length=160)
    recipient_phone: str | None = Field(default=None, min_length=8, max_length=32)


class PodOtpSentResponse(BaseModel):
    booking_id: uuid.UUID
    masked_contact: str
    expires_at: datetime
    dev_otp_preview: str | None = None


class PodVerifyRequest(BaseModel):
    otp_code: str = Field(min_length=4, max_length=12)
    recipient_name: str | None = Field(default=None, max_length=160)
    pod_photo_keys: list[str] = Field(default_factory=list, max_length=6)
    notes: str | None = Field(default=None, max_length=500)


class DeliveryProofRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    recipient_name: str
    otp_sent_at: datetime
    otp_expires_at: datetime
    verified_at: datetime | None
    pod_photo_keys: list[str]
    pod_photo_urls: list[str] = []
    notes: str | None


class ShipmentTrackingRead(BaseModel):
    booking_id: uuid.UUID
    booking_code: str
    status: BookingStatus
    origin_name: str
    destination_name: str
    vehicle_registration: str
    lr_available: bool
    pickup_verification: PickupVerificationRead | None = None
    milestones: list[ShipmentMilestoneRead] = []
    delivery_proof: DeliveryProofRead | None = None
    settlement_status: str | None = None
