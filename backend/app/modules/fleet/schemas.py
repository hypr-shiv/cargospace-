import re
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.fleet.models import PermitType, VehicleType


class TransportAssetCreate(BaseModel):
    registration_number: str = Field(min_length=4, max_length=24)
    vehicle_type: VehicleType
    internal_length_mm: int = Field(gt=0, le=20_000)
    internal_width_mm: int = Field(gt=0, le=4_000)
    internal_height_mm: int = Field(gt=0, le=4_500)
    door_width_mm: int = Field(gt=0, le=4_000)
    door_height_mm: int = Field(gt=0, le=4_500)
    clearance_mm: int = Field(default=30, ge=0, le=500)
    max_payload_grams: int = Field(gt=0, le=100_000_000)

    rc_expiry_date: date
    permit_type: PermitType
    permit_expiry_date: date
    fitness_expiry_date: date
    insurance_expiry_date: date

    @field_validator("registration_number", mode="before")
    @classmethod
    def normalize_reg_number(cls, value: str) -> str:
        return re.sub(r"[\s-]+", "", value.strip().upper())

    @model_validator(mode="after")
    def validate_door_fits_interior(self):
        if self.door_width_mm > self.internal_width_mm:
            raise ValueError("door_width_mm cannot exceed internal_width_mm")
        if self.door_height_mm > self.internal_height_mm:
            raise ValueError("door_height_mm cannot exceed internal_height_mm")
        return self


class TransportAssetUpdate(BaseModel):
    vehicle_type: VehicleType | None = None
    internal_length_mm: int | None = Field(default=None, gt=0, le=20_000)
    internal_width_mm: int | None = Field(default=None, gt=0, le=4_000)
    internal_height_mm: int | None = Field(default=None, gt=0, le=4_500)
    door_width_mm: int | None = Field(default=None, gt=0, le=4_000)
    door_height_mm: int | None = Field(default=None, gt=0, le=4_500)
    clearance_mm: int | None = Field(default=None, ge=0, le=500)
    max_payload_grams: int | None = Field(default=None, gt=0, le=100_000_000)

    rc_expiry_date: date | None = None
    permit_type: PermitType | None = None
    permit_expiry_date: date | None = None
    fitness_expiry_date: date | None = None
    insurance_expiry_date: date | None = None
    is_active: bool | None = None


class TransportAssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_id: uuid.UUID
    registration_number: str
    vehicle_type: VehicleType
    internal_length_mm: int
    internal_width_mm: int
    internal_height_mm: int
    door_width_mm: int
    door_height_mm: int
    clearance_mm: int
    max_payload_grams: int
    rc_expiry_date: date
    permit_type: PermitType
    permit_expiry_date: date
    fitness_expiry_date: date
    insurance_expiry_date: date
    is_active: bool
    created_at: datetime
