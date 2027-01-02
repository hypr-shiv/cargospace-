import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.admin_trust.models import DisputeStatus
from app.modules.providers.models import TrustTier


class ProviderDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    trust_tier: TrustTier = TrustTier.TIER_1
    notes: str | None = Field(default=None, max_length=1000)


class ReviewCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    trader_id: uuid.UUID
    provider_id: uuid.UUID
    rating: int
    comment: str | None
    created_at: datetime


class DisputeCreateRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=2000)
    evidence_keys: list[str] = Field(default_factory=list, max_length=6)


class DisputeResolveRequest(BaseModel):
    resolution: Literal["REFUND_TRADER", "RELEASE_PROVIDER", "REJECT"]
    refund_amount_paise: int | None = Field(default=None, gt=0)
    resolution_notes: str = Field(min_length=3, max_length=1000)


class DisputeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    opened_by_user_id: uuid.UUID
    reason: str
    description: str
    evidence_keys: list[str]
    status: DisputeStatus
    resolution_notes: str | None
    refund_amount_paise: int | None
    resolved_by_admin_id: uuid.UUID | None
    created_at: datetime
    resolved_at: datetime | None


class SettlementRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    provider_id: uuid.UUID
    gross_amount_paise: int
    platform_fee_paise: int
    net_payout_paise: int
    status: str
    scheduled_for: datetime
    released_at: datetime | None
    payout_reference: str | None
    created_at: datetime
