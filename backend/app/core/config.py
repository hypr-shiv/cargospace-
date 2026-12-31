from functools import lru_cache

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

    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "cargoshare-private"
    S3_REGION: str = "ap-south-1"
    S3_PRESIGN_EXPIRY_SECONDS: int = 300

    KYC_PROVIDER: str = "manual"
    MAPS_PROVIDER: str = "osrm"
    OSRM_BASE_URL: str = "https://router.project-osrm.org"
    NOMINATIM_BASE_URL: str = "https://nominatim.openstreetmap.org"

    PAYMENT_PROVIDER: str = "razorpay"
    RAZORPAY_KEY_ID: str = "rzp_test_placeholder"
    RAZORPAY_KEY_SECRET: str = "rzp_test_secret"
    RAZORPAY_WEBHOOK_SECRET: str = "rzp_webhook_secret"
    CASHFREE_APP_ID: str = "cf_test_app"
    CASHFREE_SECRET_KEY: str = "cf_test_secret"
    CASHFREE_WEBHOOK_SECRET: str = "cf_webhook_secret"
    HOLD_TTL_MINUTES: int = 10
    PLATFORM_FEE_BPS: int = 500

    FIREBASE_PROJECT_ID: str | None = None
    FIREBASE_CREDENTIALS_PATH: str | None = None

    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
