from typing import Literal

from pydantic import BaseModel, Field

from app.modules.providers.models import TrustTier


class ProviderDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    trust_tier: TrustTier = TrustTier.TIER_1
    notes: str | None = Field(default=None, max_length=1000)
