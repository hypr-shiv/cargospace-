import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.journeys.models import JourneyStatus


class JourneyCreate(BaseModel):
    asset_id: uuid.UUID
    origin_name: str = Field(min_length=2, max_length=255)
    destination_name: str = Field(min_length=2, max_length=255)
    origin_lat: float | None = Field(default=None, ge=-90, le=90)
    origin_lng: float | None = Field(default=None, ge=-180, le=180)
    destination_lat: float | None = Field(default=None, ge=-90, le=90)
    destination_lng: float | None = Field(default=None, ge=-180, le=180)
    departure_at: datetime
    estimated_arrival_at: datetime

    @model_validator(mode="after")
    def validate_schedule_and_coords(self):
        if self.estimated_arrival_at <= self.departure_at:
            raise ValueError("estimated_arrival_at must be after departure_at")
        if (self.origin_lat is None) != (self.origin_lng is None):
            raise ValueError("Provide both origin_lat and origin_lng or omit both")
        if (self.destination_lat is None) != (self.destination_lng is None):
            raise ValueError("Provide both destination_lat and destination_lng or omit both")
        return self


class AssignDriverRequest(BaseModel):
    driver_identifier: str | None = Field(default=None, min_length=3, max_length=255)
    driver_user_id: uuid.UUID | None = None


class JourneyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_id: uuid.UUID
    asset_id: uuid.UUID
    driver_user_id: uuid.UUID | None = None
    origin_name: str
    origin_lat: float
    origin_lng: float
    destination_name: str
    destination_lat: float
    destination_lng: float
    route_coords: list[list[float]]
    distance_meters: int
    duration_seconds: int
    departure_at: datetime
    estimated_arrival_at: datetime
    status: JourneyStatus
    created_at: datetime
