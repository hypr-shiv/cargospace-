from app.integrations.base import KYCSubmissionResult


class ManualAdminKYCVerifier:
    """Phase 1 Tier-1 manual KYC queue adapter."""

    async def submit_provider_kyc(
        self,
        provider_id: str,
        business_name: str,
        pan_number: str,
        gstin: str | None,
    ) -> KYCSubmissionResult:
        return KYCSubmissionResult(
            status="PENDING_REVIEW",
            assigned_tier="NONE",
            message=f"Queued {business_name} ({pan_number}) for Tier 1 admin verification",
        )
