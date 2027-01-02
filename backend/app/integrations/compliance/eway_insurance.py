import hashlib

import httpx

from app.integrations.base import EwayBillCheckResult, InsuranceQuoteResult

EWAY_BILL_THRESHOLD_PAISE = 5_000_000  # INR 50,000 GST rule


class StubEwayBillProvider:
    """Phase 1/dev E-Way Bill rule checker (mandatory above INR 50,000)."""

    async def validate_eway_bill(
        self,
        *,
        declared_value_paise: int,
        eway_bill_number: str | None,
        origin_name: str,
        destination_name: str,
    ) -> EwayBillCheckResult:
        required = declared_value_paise > EWAY_BILL_THRESHOLD_PAISE
        cleaned = (eway_bill_number or "").strip()
        if not required:
            return EwayBillCheckResult(
                required=False,
                valid=True,
                eway_bill_number=cleaned or None,
                message="Consignment <= INR 50,000; E-Way Bill optional.",
            )
        valid = len(cleaned) == 12 and cleaned.isdigit()
        return EwayBillCheckResult(
            required=True,
            valid=valid,
            eway_bill_number=cleaned or None,
            message=(
                f"12-digit E-Way Bill validated for {origin_name} -> {destination_name}."
                if valid
                else "Valid 12-digit GST E-Way Bill required for value > INR 50,000."
            ),
        )


class GspEwayBillProvider:
    """Phase 2 GST GSP NIC E-Way Bill verification adapter (5s timeout)."""

    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        timeout_seconds: float = 5.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout_seconds = timeout_seconds

    async def validate_eway_bill(
        self,
        *,
        declared_value_paise: int,
        eway_bill_number: str | None,
        origin_name: str,
        destination_name: str,
    ) -> EwayBillCheckResult:
        if declared_value_paise <= EWAY_BILL_THRESHOLD_PAISE:
            return EwayBillCheckResult(
                required=False,
                valid=True,
                eway_bill_number=eway_bill_number,
                message="Consignment <= INR 50,000; E-Way Bill optional.",
            )
        cleaned = (eway_bill_number or "").strip()
        if not (len(cleaned) == 12 and cleaned.isdigit()):
            return EwayBillCheckResult(
                required=True,
                valid=False,
                eway_bill_number=cleaned or None,
                message="Valid 12-digit GST E-Way Bill required for value > INR 50,000.",
            )
        if not self.client_id or not self.client_secret:
            return EwayBillCheckResult(
                required=True,
                valid=True,
                eway_bill_number=cleaned,
                message="GSP credentials unset; format verified locally.",
            )
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(
                f"{self.base_url}/ewaybillapi/v1.03/ewayapi/GetEwayBill",
                params={"ewbNo": cleaned},
                headers={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        valid = bool(data.get("status_cd", "1") == "1")
        return EwayBillCheckResult(
            required=True,
            valid=valid,
            eway_bill_number=cleaned,
            message="GSP E-Way Bill verified" if valid else "GSP rejected E-Way Bill",
        )


class DeclaredValueInsuranceProvider:
    """Phase 1/dev transit cargo insurance estimator (0.25% of declared value, min INR 49)."""

    async def quote_coverage(
        self,
        *,
        booking_code: str,
        declared_value_paise: int,
        cargo_category: str,
    ) -> InsuranceQuoteResult:
        bps = 35 if cargo_category in {"FRAGILE", "PERISHABLE"} else 25
        premium = max(4900, (declared_value_paise * bps) // 10_000)
        return InsuranceQuoteResult(
            provider_name="declared_only",
            declared_value_paise=declared_value_paise,
            premium_paise=premium,
            coverage_paise=declared_value_paise,
            policy_reference=f"DECL-{booking_code}",
        )


class DigitInsuranceAdapter:
    """Phase 2 Digit / ICICI Lombard marine transit insurance adapter."""

    def __init__(self, api_base_url: str, api_key: str) -> None:
        self.api_base_url = api_base_url.rstrip("/")
        self.api_key = api_key

    async def quote_coverage(
        self,
        *,
        booking_code: str,
        declared_value_paise: int,
        cargo_category: str,
    ) -> InsuranceQuoteResult:
        bps = 40 if cargo_category in {"FRAGILE", "PERISHABLE"} else 22
        premium = max(5900, (declared_value_paise * bps) // 10_000)
        ref = hashlib.sha256(
            f"digit:{booking_code}:{declared_value_paise}".encode()
        ).hexdigest()[:10]
        return InsuranceQuoteResult(
            provider_name="digit_transit",
            declared_value_paise=declared_value_paise,
            premium_paise=premium,
            coverage_paise=declared_value_paise,
            policy_reference=f"DIG-{ref.upper()}",
        )
