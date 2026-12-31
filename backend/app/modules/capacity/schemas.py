import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.capacity.models import AllocationType, ListingStatus


class CapacityListingCreate(BaseModel):
    journey_id: uuid.UUID
    price_per_kg_paise: int = Field(gt=0)
    volumetric_divisor: int = Field(default=5000, ge=1000, le=20000)
    accepted_categories: list[str] = Field(default_factory=lambda: ["GENERAL", "AGRI", "FMCG"])
    excluded_flags: list[str] = Field(default_factory=lambda: ["HAZMAT"])
    cut_off_at: datetime
    offline_occupied_length_mm: int = Field(default=0, ge=0)
    offline_occupied_weight_grams: int = Field(default=0, ge=0)


class CapacityListingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    journey_id: uuid.UUID
    asset_id: uuid.UUID
    provider_id: uuid.UUID
    usable_length_mm: int
    usable_width_mm: int
    usable_height_mm: int
    door_width_mm: int
    door_height_mm: int
    clearance_mm: int
    usable_weight_grams: int
    allocated_weight_grams: int
    remaining_weight_grams: int
    usable_floor_area_mm2: int
    allocated_floor_area_mm2: int
    remaining_floor_area_mm2: int
    price_per_kg_paise: int
    volumetric_divisor: int
    accepted_categories: list[str]
    excluded_flags: list[str]
    cut_off_at: datetime
    status: ListingStatus
    created_at: datetime


class FloorRectRead(BaseModel):
    id: uuid.UUID
    allocation_id: uuid.UUID
    booking_id: uuid.UUID | None
    allocation_type: AllocationType
    label: str
    x_mm: int
    y_mm: int
    length_mm: int
    width_mm: int
    used_height_mm: int
    rotated: bool
    is_locked: bool


class CapacityLayoutRead(BaseModel):
    listing_id: uuid.UUID
    usable_length_mm: int
    usable_width_mm: int
    usable_height_mm: int
    clearance_mm: int
    effective_length_mm: int
    effective_width_mm: int
    rects: list[FloorRectRead]
