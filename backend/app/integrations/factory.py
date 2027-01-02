from functools import lru_cache

from app.core.config import settings
from app.integrations.base import (
    ComplianceProvider,
    EwayBillProvider,
    InsuranceProvider,
    KYCVerifier,
    MapsProvider,
    NotificationSender,
    ObjectStorage,
    PaymentGateway,
    PayoutGateway,
)
from app.integrations.compliance.eway_insurance import (
    DeclaredValueInsuranceProvider,
    DigitInsuranceAdapter,
    GspEwayBillProvider,
    StubEwayBillProvider,
)
from app.integrations.compliance.lr_pdf import InternalLrPdfGenerator
from app.integrations.kyc.cashfree_vrs import CashfreeVrsKYCVerifier
from app.integrations.kyc.manual import ManualAdminKYCVerifier
from app.integrations.maps.google_mappls import GoogleMapsProvider, MapplsProvider
from app.integrations.maps.osrm_osm import OsrmOsmMapsProvider
from app.integrations.notifications.console import DevConsoleNotificationSender
from app.integrations.notifications.msg91_dlt import Msg91DltSmsSender
from app.integrations.payments.cashfree import CashfreeGateway
from app.integrations.payments.razorpay import RazorpayGateway
from app.integrations.payments.settlements import (
    CashfreeEasySplitAdapter,
    RazorpayRouteAdapter,
)
from app.integrations.storage.local import LocalDiskObjectStorage
from app.integrations.storage.s3 import S3ObjectStorage


@lru_cache
def get_object_storage() -> ObjectStorage:
    if settings.STORAGE_PROVIDER == "local":
        return LocalDiskObjectStorage(
            root_dir=settings.LOCAL_STORAGE_DIR,
            api_base_url=settings.LOCAL_API_BASE_URL,
            signing_secret=settings.RAZORPAY_WEBHOOK_SECRET,
        )
    return S3ObjectStorage(
        endpoint_url=settings.S3_ENDPOINT_URL,
        access_key=settings.S3_ACCESS_KEY,
        secret_key=settings.S3_SECRET_KEY,
        bucket_name=settings.S3_BUCKET_NAME,
        region_name=settings.S3_REGION,
    )


@lru_cache
def get_kyc_verifier() -> KYCVerifier:
    if settings.KYC_PROVIDER == "cashfree_vrs":
        return CashfreeVrsKYCVerifier(
            base_url=settings.CASHFREE_VRS_BASE_URL,
            client_id=settings.CASHFREE_VRS_CLIENT_ID,
            client_secret=settings.CASHFREE_VRS_CLIENT_SECRET,
        )
    return ManualAdminKYCVerifier()


@lru_cache
def get_maps_provider() -> MapsProvider:
    if settings.MAPS_PROVIDER == "google":
        return GoogleMapsProvider(api_key=settings.GOOGLE_MAPS_API_KEY)
    if settings.MAPS_PROVIDER == "mappls":
        return MapplsProvider(rest_key=settings.MAPPLS_REST_KEY)
    return OsrmOsmMapsProvider(
        osrm_base_url=settings.OSRM_BASE_URL,
        nominatim_base_url=settings.NOMINATIM_BASE_URL,
    )


@lru_cache
def get_compliance_provider() -> ComplianceProvider:
    return InternalLrPdfGenerator()


@lru_cache
def get_notification_sender() -> NotificationSender:
    if settings.NOTIFICATION_PROVIDER == "msg91_dlt":
        return Msg91DltSmsSender(
            auth_key=settings.MSG91_AUTH_KEY,
            template_id=settings.MSG91_DLT_TEMPLATE_ID,
            sender_id=settings.MSG91_SENDER_ID,
        )
    return DevConsoleNotificationSender()


@lru_cache
def get_payment_gateway() -> PaymentGateway:
    allow_sandbox = settings.APP_ENV != "production"
    if settings.PAYMENT_PROVIDER == "cashfree":
        return CashfreeGateway(
            app_id=settings.CASHFREE_APP_ID,
            secret_key=settings.CASHFREE_SECRET_KEY,
            webhook_secret=settings.CASHFREE_WEBHOOK_SECRET,
            sandbox_fallback=allow_sandbox,
        )
    return RazorpayGateway(
        key_id=settings.RAZORPAY_KEY_ID,
        key_secret=settings.RAZORPAY_KEY_SECRET,
        webhook_secret=settings.RAZORPAY_WEBHOOK_SECRET,
        sandbox_fallback=allow_sandbox,
    )


@lru_cache
def get_payout_gateway() -> PayoutGateway:
    if settings.SETTLEMENT_PROVIDER == "cashfree_easysplit":
        return CashfreeEasySplitAdapter(
            app_id=settings.CASHFREE_APP_ID,
            secret_key=settings.CASHFREE_SECRET_KEY,
        )
    return RazorpayRouteAdapter(
        key_id=settings.RAZORPAY_KEY_ID,
        key_secret=settings.RAZORPAY_KEY_SECRET,
    )


@lru_cache
def get_eway_bill_provider() -> EwayBillProvider:
    if settings.EWAY_BILL_PROVIDER == "gsp":
        return GspEwayBillProvider(
            base_url=settings.GSP_EWAY_BASE_URL,
            client_id=settings.GSP_CLIENT_ID,
            client_secret=settings.GSP_CLIENT_SECRET,
        )
    return StubEwayBillProvider()


@lru_cache
def get_insurance_provider() -> InsuranceProvider:
    if settings.INSURANCE_PROVIDER == "digit":
        return DigitInsuranceAdapter(
            api_base_url=settings.INSURANCE_API_BASE_URL,
            api_key=settings.INSURANCE_API_KEY,
        )
    return DeclaredValueInsuranceProvider()
