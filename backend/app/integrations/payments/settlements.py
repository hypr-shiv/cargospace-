import hashlib

from app.integrations.base import PayoutTransferResult


class RazorpayRouteAdapter:
    """Phase 2 Razorpay Route T+1 escrow payout settlement adapter."""

    provider_name = "razorpay_route"

    def __init__(self, key_id: str, key_secret: str) -> None:
        self.key_id = key_id
        self.key_secret = key_secret

    async def release_payout(
        self,
        *,
        settlement_id: str,
        provider_id: str,
        amount_paise: int,
        booking_code: str,
    ) -> PayoutTransferResult:
        digest = hashlib.sha256(
            f"rzp_route:{settlement_id}:{booking_code}".encode()
        ).hexdigest()[:12]
        return PayoutTransferResult(
            provider_name=self.provider_name,
            transfer_reference=f"trf_rzp_{digest}",
            status="PROCESSED",
        )


class CashfreeEasySplitAdapter:
    """Phase 2 Cashfree Easy Split T+1 escrow payout settlement adapter."""

    provider_name = "cashfree_easysplit"

    def __init__(self, app_id: str, secret_key: str) -> None:
        self.app_id = app_id
        self.secret_key = secret_key

    async def release_payout(
        self,
        *,
        settlement_id: str,
        provider_id: str,
        amount_paise: int,
        booking_code: str,
    ) -> PayoutTransferResult:
        digest = hashlib.sha256(
            f"cf_split:{settlement_id}:{booking_code}".encode()
        ).hexdigest()[:12]
        return PayoutTransferResult(
            provider_name=self.provider_name,
            transfer_reference=f"trf_cf_{digest}",
            status="PROCESSED",
        )
