import base64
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


class CashfreeGateway:
    provider_name = "cashfree"

    def __init__(
        self,
        app_id: str,
        secret_key: str,
        webhook_secret: str,
        base_url: str = "https://sandbox.cashfree.com/pg",
        sandbox_fallback: bool = False,
    ) -> None:
        self.app_id = app_id
        self.secret_key = secret_key
        self.webhook_secret = webhook_secret
        self.base_url = base_url.rstrip("/")
        self.sandbox_fallback = sandbox_fallback

    def _use_local_sandbox(self) -> bool:
        return self.sandbox_fallback and (
            not self.app_id
            or not self.secret_key
            or self.app_id == "cf_test_app"
            or self.secret_key == "cf_test_secret"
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
                gateway_order_id=f"cf_sandbox_{uuid.uuid4().hex[:12]}",
                amount_paise=amount_paise,
                currency="INR",
                checkout_key=f"session_sandbox_{receipt}",
            )
        headers = {
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
            "x-api-version": "2023-08-01",
        }
        payload = {
            "order_id": receipt,
            "order_amount": round(amount_paise / 100, 2),
            "order_currency": "INR",
            "order_note": (notes or {}).get("booking_code", receipt),
        }
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.base_url}/orders",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(
                status_code=502,
                code="payment_gateway_error",
                message="Could not initialize Cashfree payment order",
            ) from exc

        return GatewayOrderResult(
            gateway_provider=self.provider_name,
            gateway_order_id=str(data.get("order_id", receipt)),
            amount_paise=amount_paise,
            currency="INR",
            checkout_key=str(data.get("payment_session_id", self.app_id)),
        )

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        digest = hmac.new(
            self.webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).digest()
        expected = base64.b64encode(digest).decode("utf-8")
        return hmac.compare_digest(expected, signature.strip())

    def parse_webhook_event(self, payload: dict) -> ParsedWebhookEvent:
        data = payload.get("data", {})
        order = data.get("order", {})
        payment = data.get("payment", {})
        return ParsedWebhookEvent(
            event_id=str(payload.get("event_id") or payment.get("cf_payment_id", "")),
            event_type=str(payload.get("type", "")),
            gateway_order_id=str(order.get("order_id", "")),
            gateway_payment_id=str(payment.get("cf_payment_id", "")),
            amount_paise=int(round(float(payment.get("payment_amount", 0)) * 100)),
        )

    async def create_refund(
        self,
        gateway_payment_id: str,
        amount_paise: int,
        idempotency_key: str,
    ) -> GatewayRefundResult:
        if self._use_local_sandbox():
            return GatewayRefundResult(
                gateway_refund_id=f"cf_rfnd_sandbox_{uuid.uuid4().hex[:12]}",
                status="PROCESSED",
            )
        headers = {
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
            "x-api-version": "2023-08-01",
            "x-idempotency-key": idempotency_key,
        }
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.base_url}/orders/{gateway_payment_id}/refunds",
                    headers=headers,
                    json={
                        "refund_amount": round(amount_paise / 100, 2),
                        "refund_id": idempotency_key[:40],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(
                status_code=502,
                code="payment_refund_error",
                message="Could not submit Cashfree refund",
            ) from exc

        return GatewayRefundResult(
            gateway_refund_id=str(data.get("cf_refund_id", idempotency_key)),
            status=str(data.get("refund_status", "SUCCESS")).upper(),
        )
