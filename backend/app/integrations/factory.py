from functools import lru_cache

from app.core.config import settings
from app.integrations.base import (
    ComplianceProvider,
    KYCVerifier,
    MapsProvider,
    NotificationSender,
    ObjectStorage,
    PaymentGateway,
)
from app.integrations.compliance.lr_pdf import InternalLrPdfGenerator
from app.integrations.kyc.manual import ManualAdminKYCVerifier
from app.integrations.maps.osrm_osm import OsrmOsmMapsProvider
from app.integrations.notifications.console import DevConsoleNotificationSender
from app.integrations.payments.cashfree import CashfreeGateway
from app.integrations.payments.razorpay import RazorpayGateway
from app.integrations.storage.s3 import S3ObjectStorage


@lru_cache
def get_object_storage() -> ObjectStorage:
    return S3ObjectStorage(
        endpoint_url=settings.S3_ENDPOINT_URL,
        access_key=settings.S3_ACCESS_KEY,
        secret_key=settings.S3_SECRET_KEY,
        bucket_name=settings.S3_BUCKET_NAME,
        region_name=settings.S3_REGION,
    )


@lru_cache
def get_kyc_verifier() -> KYCVerifier:
    # Phase 1.5/2 will switch on settings.KYC_PROVIDER == "cashfree_vrs"
    return ManualAdminKYCVerifier()


@lru_cache
def get_maps_provider() -> MapsProvider:
    # Phase 1.5/2 will switch on settings.MAPS_PROVIDER == "mappls" | "google"
    return OsrmOsmMapsProvider(
        osrm_base_url=settings.OSRM_BASE_URL,
        nominatim_base_url=settings.NOMINATIM_BASE_URL,
    )


@lru_cache
def get_compliance_provider() -> ComplianceProvider:
    return InternalLrPdfGenerator()


@lru_cache
def get_notification_sender() -> NotificationSender:
    # Phase 6 will switch on settings.NOTIFICATION_PROVIDER == "msg91_whatsapp"
    return DevConsoleNotificationSender()


@lru_cache
def get_payment_gateway() -> PaymentGateway:
    if settings.PAYMENT_PROVIDER == "cashfree":
        return CashfreeGateway(
            app_id=settings.CASHFREE_APP_ID,
            secret_key=settings.CASHFREE_SECRET_KEY,
            webhook_secret=settings.CASHFREE_WEBHOOK_SECRET,
        )
    return RazorpayGateway(
        key_id=settings.RAZORPAY_KEY_ID,
        key_secret=settings.RAZORPAY_KEY_SECRET,
        webhook_secret=settings.RAZORPAY_WEBHOOK_SECRET,
    )
