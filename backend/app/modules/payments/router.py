import hashlib
import hmac
import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.integrations.base import (
    ComplianceProvider,
    NotificationSender,
    ObjectStorage,
    PaymentGateway,
)
from app.integrations.factory import (
    get_compliance_provider,
    get_notification_sender,
    get_object_storage,
    get_payment_gateway,
)
from app.modules.bookings.service import get_authorized_booking
from app.modules.identity.models import User
from app.modules.payments.models import PaymentLedger, PaymentOrder
from app.modules.payments.schemas import (
    PaymentLedgerRead,
    PaymentOrderCreate,
    PaymentOrderRead,
    SandboxConfirmRequest,
    WebhookAckResponse,
)
from app.modules.payments.service import (
    create_payment_order_for_booking,
    process_payment_webhook,
)

router = APIRouter(prefix="/payments", tags=["Payments & Escrow"])


@router.post("/orders", response_model=PaymentOrderRead, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    payload: PaymentOrderCreate,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
) -> PaymentOrderRead:
    return await create_payment_order_for_booking(db, user.id, payload.booking_id, gateway)


@router.post("/webhooks/{provider}", response_model=WebhookAckResponse)
async def payment_webhook(
    provider: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
    compliance: Annotated[ComplianceProvider, Depends(get_compliance_provider)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
    notifications: Annotated[NotificationSender, Depends(get_notification_sender)],
) -> WebhookAckResponse:
    raw_body = await request.body()
    signature = (
        request.headers.get("X-Razorpay-Signature")
        or request.headers.get("x-webhook-signature")
        or ""
    )
    return await process_payment_webhook(
        db,
        raw_body,
        signature,
        gateway,
        compliance=compliance,
        storage=storage,
        notifications=notifications,
    )


@router.get("/bookings/{booking_id}/ledger", response_model=list[PaymentLedgerRead])
async def get_booking_ledger(
    booking_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[PaymentLedgerRead]:
    await get_authorized_booking(db, user.id, user.role, booking_id)
    rows = (
        await db.scalars(
            select(PaymentLedger)
            .where(PaymentLedger.booking_id == booking_id)
            .order_by(PaymentLedger.created_at.asc())
        )
    ).all()
    return [PaymentLedgerRead.model_validate(item) for item in rows]


@router.post("/sandbox/confirm", response_model=WebhookAckResponse)
async def confirm_sandbox_payment(
    payload: SandboxConfirmRequest,
    user: Annotated[User, Depends(require_roles("TRADER"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
    compliance: Annotated[ComplianceProvider, Depends(get_compliance_provider)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
    notifications: Annotated[NotificationSender, Depends(get_notification_sender)],
) -> WebhookAckResponse:
    """Development-only helper to simulate a signed gateway payment.captured webhook."""
    if settings.APP_ENV == "production":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    booking = await get_authorized_booking(db, user.id, "TRADER", payload.booking_id)
    order = await db.scalar(
        select(PaymentOrder)
        .where(PaymentOrder.booking_id == booking.id)
        .order_by(PaymentOrder.created_at.desc())
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Create a payment order first",
        )

    wh_body = json.dumps(
        {
            "event_id": f"evt_sandbox_{uuid.uuid4().hex[:12]}",
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": f"pay_sandbox_{uuid.uuid4().hex[:10]}",
                        "order_id": order.gateway_order_id,
                        "amount": order.amount_paise,
                    }
                }
            },
        }
    ).encode()
    secret = getattr(gateway, "webhook_secret", None) or (
        settings.CASHFREE_WEBHOOK_SECRET
        if gateway.provider_name == "cashfree"
        else settings.RAZORPAY_WEBHOOK_SECRET
    )
    sig = hmac.new(secret.encode(), wh_body, hashlib.sha256).hexdigest()
    return await process_payment_webhook(
        db,
        wh_body,
        sig,
        gateway,
        compliance=compliance,
        storage=storage,
        notifications=notifications,
    )
