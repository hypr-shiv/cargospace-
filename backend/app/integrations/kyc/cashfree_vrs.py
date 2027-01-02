import httpx

from app.integrations.base import KYCSubmissionResult


class CashfreeVrsKYCVerifier:
    """Phase 2 automated PAN / GSTIN verification via Cashfree Verification Suite."""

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

    async def submit_provider_kyc(
        self,
        provider_id: str,
        business_name: str,
        pan_number: str,
        gstin: str | None,
    ) -> KYCSubmissionResult:
        if not self.client_id or not self.client_secret:
            return KYCSubmissionResult(
                status="PENDING_REVIEW",
                assigned_tier="NONE",
                message="Cashfree VRS credentials unset; queued for manual review",
            )

        headers = {
            "x-client-id": self.client_id,
            "x-client-secret": self.client_secret,
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                pan_resp = await client.post(
                    f"{self.base_url}/pan",
                    headers=headers,
                    json={"pan": pan_number, "name": business_name},
                )
                pan_resp.raise_for_status()
                pan_data = pan_resp.json()
                pan_valid = bool(pan_data.get("valid", True))

                gst_valid = True
                if gstin:
                    gst_resp = await client.post(
                        f"{self.base_url}/gstin",
                        headers=headers,
                        json={"GSTIN": gstin},
                    )
                    gst_resp.raise_for_status()
                    gst_valid = bool(gst_resp.json().get("valid", True))

            if pan_valid and gst_valid:
                return KYCSubmissionResult(
                    status="APPROVED",
                    assigned_tier="TIER_2",
                    message=f"Automated Tier-2 VRS verification passed for {business_name}",
                )
            return KYCSubmissionResult(
                status="PENDING_REVIEW",
                assigned_tier="TIER_1",
                message="Automated PAN/GSTIN verification flagged mismatch; queued for review",
            )
        except httpx.HTTPError:
            return KYCSubmissionResult(
                status="PENDING_REVIEW",
                assigned_tier="NONE",
                message="Cashfree VRS upstream timeout; queued for fallback admin review",
            )
