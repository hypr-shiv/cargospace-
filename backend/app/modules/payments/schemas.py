import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.payments.models import LedgerEntryType, PaymentOrderStatus


class PaymentOrderCreate(BaseModel):
    booking_id: uuid.UUID


class SandboxConfirmRequest(BaseModel):
    booking_id: uuid.UUID


class PaymentOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    gateway_provider: str
    gateway_order_id: str
    amount_paise: int
    currency: str
    status: PaymentOrderStatus
    expire_by: datetime
    checkout_key: str | None = None


class PaymentLedgerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    entry_type: LedgerEntryType
    amount_paise: int
    reference_id: str
    notes: str | None
    created_at: datetime


class WebhookAckResponse(BaseModel):
    status: str
    booking_id: uuid.UUID | None = None
    booking_status: str | None = None
