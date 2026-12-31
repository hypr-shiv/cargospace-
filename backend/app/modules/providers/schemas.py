import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.providers.models import (
    BusinessType,
    DocStatus,
    ProviderDocType,
    TrustTier,
    VerificationStatus,
)

ALLOWED_DOC_CONTENT_TYPES = Literal[
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
]


class ProviderApplyRequest(BaseModel):
    business_name: str = Field(min_length=2, max_length=200)
    business_type: BusinessType
    pan_number: str = Field(pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]$")
    gstin: str | None = Field(
        default=None,
        pattern=r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$",
    )
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    submit_for_review: bool = True

    @field_validator("pan_number", "gstin", mode="before")
    @classmethod
    def normalize_tax_ids(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        return value.strip().upper()


class DocumentPresignRequest(BaseModel):
    doc_type: ProviderDocType
    file_name: str = Field(min_length=1, max_length=255)
    content_type: ALLOWED_DOC_CONTENT_TYPES
    expiry_date: date | None = None


class DocumentPresignResponse(BaseModel):
    document_id: uuid.UUID
    upload_url: str
    object_key: str
    expires_in_seconds: int


class ProviderDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    doc_type: ProviderDocType
    file_name: str
    content_type: str
    status: DocStatus
    expiry_date: date | None
    created_at: datetime
    download_url: str | None = None


class VerificationHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID
    previous_status: VerificationStatus
    new_status: VerificationStatus
    assigned_tier: TrustTier
    notes: str | None
    created_at: datetime


class ProviderProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    business_name: str
    business_type: BusinessType
    pan_number: str
    gstin: str | None
    city: str
    state: str
    verification_status: VerificationStatus
    trust_tier: TrustTier
    rejection_reason: str | None
    submitted_at: datetime | None
    verified_at: datetime | None
    created_at: datetime
    documents: list[ProviderDocumentRead] = []
    history: list[VerificationHistoryRead] = []
