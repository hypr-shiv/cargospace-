import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.cargo.models import CargoCategory


class CargoPackageCreate(BaseModel):
    sku_label: str = Field(min_length=1, max_length=120)
    length_mm: int = Field(gt=0, le=20_000)
    width_mm: int = Field(gt=0, le=4_000)
    height_mm: int = Field(gt=0, le=4_500)
    weight_grams: int = Field(gt=0, le=50_000_000)
    quantity: int = Field(gt=0, le=5000)
    is_stackable: bool = True
    can_rotate: bool = True
    max_stack_layers: int = Field(default=10, ge=1, le=50)


class CargoPackageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku_label: str
    length_mm: int
    width_mm: int
    height_mm: int
    weight_grams: int
    quantity: int
    is_stackable: bool
    can_rotate: bool
    max_stack_layers: int


class CargoRequirementCreate(BaseModel):
    category: CargoCategory
    handling_flags: list[str] = Field(default_factory=list)
    pickup_name: str = Field(min_length=2, max_length=255)
    drop_name: str = Field(min_length=2, max_length=255)
    pickup_lat: float | None = Field(default=None, ge=-90, le=90)
    pickup_lng: float | None = Field(default=None, ge=-180, le=180)
    drop_lat: float | None = Field(default=None, ge=-90, le=90)
    drop_lng: float | None = Field(default=None, ge=-180, le=180)
    preferred_date_from: date | None = None
    preferred_date_to: date | None = None
    packages: list[CargoPackageCreate] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def validate_dates_and_coords(self):
        if (
            self.preferred_date_from is not None
            and self.preferred_date_to is not None
            and self.preferred_date_to < self.preferred_date_from
        ):
            raise ValueError("preferred_date_to cannot be before preferred_date_from")
        if (self.pickup_lat is None) != (self.pickup_lng is None):
            raise ValueError("Provide both pickup_lat and pickup_lng or omit both")
        if (self.drop_lat is None) != (self.drop_lng is None):
            raise ValueError("Provide both drop_lat and drop_lng or omit both")
        return self


class CargoRequirementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trader_id: uuid.UUID
    category: CargoCategory
    handling_flags: list[str]
    pickup_name: str
    pickup_lat: float
    pickup_lng: float
    drop_name: str
    drop_lat: float
    drop_lng: float
    preferred_date_from: date | None
    preferred_date_to: date | None
    total_weight_grams: int
    total_volume_cm3: int
    min_footprint_mm2: int
    created_at: datetime
    packages: list[CargoPackageRead]
