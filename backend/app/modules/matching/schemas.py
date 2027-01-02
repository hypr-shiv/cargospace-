import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.providers.models import TrustTier


class MatchingSearchRequest(BaseModel):
    cargo_requirement_id: uuid.UUID
    pickup_radius_km: float = Field(default=35.0, ge=1.0, le=300.0)
    drop_radius_km: float = Field(default=35.0, ge=1.0, le=300.0)
    sort_by: Literal["PRICE", "DEPARTURE", "DURATION"] = "PRICE"


class PreviewRectRead(BaseModel):
    id: str
    label: str
    allocation_type: Literal["OFFLINE_OCCUPANCY", "HOLD", "CONFIRMED", "CANDIDATE"]
    x_mm: int
    y_mm: int
    length_mm: int
    width_mm: int
    used_height_mm: int
    rotated: bool
    is_locked: bool


class LayoutPreviewRead(BaseModel):
    effective_length_mm: int
    effective_width_mm: int
    effective_height_mm: int = 2000
    rects: list[PreviewRectRead]


class MatchingCandidateRead(BaseModel):
    listing_id: uuid.UUID
    journey_id: uuid.UUID
    provider_id: uuid.UUID
    provider_name: str
    trust_tier: TrustTier
    origin_name: str
    destination_name: str
    departure_at: datetime
    estimated_arrival_at: datetime
    cut_off_at: datetime
    distance_meters: int
    duration_seconds: int
    remaining_weight_grams: int
    actual_weight_grams: int
    volumetric_weight_grams: int
    chargeable_weight_grams: int
    price_per_kg_paise: int
    estimated_price_paise: int
    used_repack: bool
    layout_preview: LayoutPreviewRead


class MatchingSearchResponse(BaseModel):
    cargo_requirement_id: uuid.UUID
    stage1_candidates: int
    matches: list[MatchingCandidateRead]
