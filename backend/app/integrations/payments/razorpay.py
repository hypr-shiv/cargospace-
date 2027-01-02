import hashlib
import hmac
import uuid

import httpx

from app.core.exceptions import AppError
from app.integrations.base import (
    GatewayOrderResult,
    GatewayRefundResult,
    ParsedWebhookEvent,
)


class RazorpayGateway:
    provider_name = "razorpay"

    def __init__(
        self,
        key_id: str,
        key_secret: str,
        webhook_secret: str,
        base_url: str = "https://api.razorpay.com/v1",
        sandbox_fallback: bool = False,
    ) -> None:
        self.key_id = key_id
        self.key_secret = key_secret
        self.webhook_secret = webhook_secret
        self.base_url = base_url.rstrip("/")
        self.sandbox_fallback = sandbox_fallback

    def _use_local_sandbox(self) -> bool:
        return self.sandbox_fallback and (
            not self.key_id
            or not self.key_secret
            or self.key_id == "rzp_test_placeholder"
            or self.key_secret == "rzp_test_secret"
        )

    async def create_order(
        self,
        amount_paise: int,
        receipt: str,
        expire_by_epoch: int,
        notes: dict[str, str] | None = None,
    ) -> GatewayOrderResult:
        if self._use_local_sandbox():
            return GatewayOrderResult(
                gateway_provider=self.provider_name,
                gateway_order_id=f"order_sandbox_{uuid.uuid4().hex[:14]}",
                amount_paise=amount_paise,
                currency="INR",
                checkout_key=self.key_id or "rzp_test_sandbox",
            )
        payload = {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt[:40],
            "notes": notes or {},
        }
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.base_url}/orders",
                    auth=(self.key_id, self.key_secret),
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(
                status_code=502,
                code="payment_gateway_error",
                message="Could not initialize Razorpay payment order",
            ) from exc

        return GatewayOrderResult(
            gateway_provider=self.provider_name,
            gateway_order_id=data["id"],
            amount_paise=int(data["amount"]),
            currency=data.get("currency", "INR"),
            checkout_key=self.key_id,
        )

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        expected = hmac.new(
            self.webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature.strip())

    def parse_webhook_event(self, payload: dict) -> ParsedWebhookEvent:
        payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        event_id = str(
            payload.get("event_id")
            or f"{payload.get('event', 'unknown')}:{payment_entity.get('id', '')}"
        )
        return ParsedWebhookEvent(
            event_id=event_id,
            event_type=str(payload.get("event", "")),
            gateway_order_id=str(payment_entity.get("order_id", "")),
            gateway_payment_id=str(payment_entity.get("id", "")),
            amount_paise=int(payment_entity.get("amount", 0)),
        )

    async def create_refund(
        self,
        gateway_payment_id: str,
        amount_paise: int,
        idempotency_key: str,
    ) -> GatewayRefundResult:
        if self._use_local_sandbox():
            return GatewayRefundResult(
                gateway_refund_id=f"rfnd_sandbox_{uuid.uuid4().hex[:14]}",
                status="PROCESSED",
            )
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.base_url}/payments/{gateway_payment_id}/refund",
                    auth=(self.key_id, self.key_secret),
                    headers={"X-Idempotency-Key": idempotency_key},
                    json={"amount": amount_paise},
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(
                status_code=502,
                code="payment_refund_error",
                message="Could not submit Razorpay refund",
            ) from exc

        return GatewayRefundResult(
            gateway_refund_id=str(data.get("id", "")),
            status=str(data.get("status", "processed")).upper(),
        )
