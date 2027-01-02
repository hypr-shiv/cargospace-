from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PresignedUpload:
    upload_url: str
    object_key: str
    expires_in_seconds: int


@dataclass(frozen=True)
class KYCSubmissionResult:
    status: str
    assigned_tier: str
    message: str


@dataclass(frozen=True)
class GeocodeResult:
    lat: float
    lng: float
    formatted_address: str


@dataclass(frozen=True)
class RouteResult:
    route_coords: list[list[float]]  # [[lng, lat], ...]
    route_wkt: str
    distance_meters: int
    duration_seconds: int


class MapsProvider(Protocol):
    async def geocode(self, query: str) -> GeocodeResult: ...

    async def get_route(
        self,
        origin: tuple[float, float],  # (lat, lng)
        destination: tuple[float, float],  # (lat, lng)
    ) -> RouteResult: ...


@dataclass(frozen=True)
class GatewayOrderResult:
    gateway_provider: str
    gateway_order_id: str
    amount_paise: int
    currency: str
    checkout_key: str


@dataclass(frozen=True)
class ParsedWebhookEvent:
    event_id: str
    event_type: str
    gateway_order_id: str
    gateway_payment_id: str
    amount_paise: int


@dataclass(frozen=True)
class GatewayRefundResult:
    gateway_refund_id: str
    status: str


class PaymentGateway(Protocol):
    provider_name: str

    async def create_order(
        self,
        amount_paise: int,
        receipt: str,
        expire_by_epoch: int,
        notes: dict[str, str] | None = None,
    ) -> GatewayOrderResult: ...

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool: ...

    def parse_webhook_event(self, payload: dict) -> ParsedWebhookEvent: ...

    async def create_refund(
        self,
        gateway_payment_id: str,
        amount_paise: int,
        idempotency_key: str,
    ) -> GatewayRefundResult: ...


class ObjectStorage(Protocol):
    async def create_presigned_upload(
        self,
        object_key: str,
        content_type: str,
        expires_seconds: int = 300,
    ) -> PresignedUpload: ...

    async def create_presigned_download(
        self,
        object_key: str,
        expires_seconds: int = 300,
    ) -> str: ...

    async def put_bytes(
        self,
        object_key: str,
        data: bytes,
        content_type: str,
    ) -> str: ...


@dataclass(frozen=True)
class GeneratedLrDocument:
    object_key: str
    qr_payload: str
    pdf_bytes: bytes


class ComplianceProvider(Protocol):
    def generate_lr_pdf(
        self,
        *,
        booking_id: str,
        booking_code: str,
        origin_name: str,
        destination_name: str,
        provider_name: str,
        vehicle_registration: str,
        cargo_category: str,
        actual_weight_grams: int,
        chargeable_weight_grams: int,
        total_amount_paise: int,
    ) -> GeneratedLrDocument: ...


class NotificationSender(Protocol):
    async def send_booking_alert(
        self,
        *,
        recipient_contact: str,
        booking_code: str,
        title: str,
        message: str,
    ) -> None: ...

    async def send_pod_otp(
        self,
        *,
        recipient_contact: str,
        booking_code: str,
        otp_code: str,
    ) -> None: ...


class KYCVerifier(Protocol):
    async def submit_provider_kyc(
        self,
        provider_id: str,
        business_name: str,
        pan_number: str,
        gstin: str | None,
    ) -> KYCSubmissionResult: ...


@dataclass(frozen=True)
class PayoutTransferResult:
    provider_name: str
    transfer_reference: str
    status: str


class PayoutGateway(Protocol):
    provider_name: str

    async def release_payout(
        self,
        *,
        settlement_id: str,
        provider_id: str,
        amount_paise: int,
        booking_code: str,
    ) -> PayoutTransferResult: ...


@dataclass(frozen=True)
class EwayBillCheckResult:
    required: bool
    valid: bool
    eway_bill_number: str | None
    message: str


class EwayBillProvider(Protocol):
    async def validate_eway_bill(
        self,
        *,
        declared_value_paise: int,
        eway_bill_number: str | None,
        origin_name: str,
        destination_name: str,
    ) -> EwayBillCheckResult: ...


@dataclass(frozen=True)
class InsuranceQuoteResult:
    provider_name: str
    declared_value_paise: int
    premium_paise: int
    coverage_paise: int
    policy_reference: str | None = None


class InsuranceProvider(Protocol):
    async def quote_coverage(
        self,
        *,
        booking_code: str,
        declared_value_paise: int,
        cargo_category: str,
    ) -> InsuranceQuoteResult: ...
