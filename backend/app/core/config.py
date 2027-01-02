import json
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CargoShare API"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+asyncpg://cargoshare:cargoshare_dev@localhost:5432/cargoshare"
    REDIS_URL: str = "redis://localhost:6379/0"

    STORAGE_PROVIDER: str = "s3"
    LOCAL_STORAGE_DIR: str = "./.local_storage"
    LOCAL_API_BASE_URL: str = "http://127.0.0.1:8000"
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "cargoshare-private"
    S3_REGION: str = "ap-south-1"
    S3_PRESIGN_EXPIRY_SECONDS: int = 300

    KYC_PROVIDER: str = "manual"
    CASHFREE_VRS_BASE_URL: str = "https://sandbox.cashfree.com/verification"
    CASHFREE_VRS_CLIENT_ID: str = ""
    CASHFREE_VRS_CLIENT_SECRET: str = ""

    MAPS_PROVIDER: str = "osrm"
    OSRM_BASE_URL: str = "https://router.project-osrm.org"
    NOMINATIM_BASE_URL: str = "https://nominatim.openstreetmap.org"
    GOOGLE_MAPS_API_KEY: str = ""
    MAPPLS_REST_KEY: str = ""

    PAYMENT_PROVIDER: str = "razorpay"
    SETTLEMENT_PROVIDER: str = "razorpay_route"
    RAZORPAY_KEY_ID: str = "rzp_test_placeholder"
    RAZORPAY_KEY_SECRET: str = "rzp_test_secret"
    RAZORPAY_WEBHOOK_SECRET: str = "rzp_webhook_secret"
    CASHFREE_APP_ID: str = "cf_test_app"
    CASHFREE_SECRET_KEY: str = "cf_test_secret"
    CASHFREE_WEBHOOK_SECRET: str = "cf_webhook_secret"
    HOLD_TTL_MINUTES: int = 10
    PLATFORM_FEE_BPS: int = 500

    NOTIFICATION_PROVIDER: str = "console"
    MSG91_AUTH_KEY: str = ""
    MSG91_DLT_TEMPLATE_ID: str = ""
    MSG91_SENDER_ID: str = "CRGSHR"

    EWAY_BILL_PROVIDER: str = "stub"
    GSP_EWAY_BASE_URL: str = "https://api.mastergst.com"
    GSP_CLIENT_ID: str = ""
    GSP_CLIENT_SECRET: str = ""

    INSURANCE_PROVIDER: str = "declared_only"
    INSURANCE_API_BASE_URL: str = ""
    INSURANCE_API_KEY: str = ""

    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_RPM: int = 180

    FIREBASE_PROJECT_ID: str | None = None
    FIREBASE_CREDENTIALS_PATH: str | None = None
    FIREBASE_CREDENTIALS_JSON: str | None = None
    ALLOW_DEV_ADMIN_LOGIN: bool = False
    ADMIN_EMAILS: list[str] = []

    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_async_database_url(cls, value: str) -> str:
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+asyncpg://" + value[len("postgres://") :]
            if value.startswith("postgresql://"):
                return "postgresql+asyncpg://" + value[len("postgresql://") :]
        return value

    @field_validator("ADMIN_EMAILS", "CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_string_list(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
