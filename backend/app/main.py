import time
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_json_logging
from app.core.rate_limit import InMemoryRateLimiter
from app.core.redis import close_redis
from app.core.security import init_firebase_app
from app.integrations.storage.router import router as local_storage_router
from app.modules.admin_trust.router import router as admin_trust_router
from app.modules.admin_trust.router import trust_router
from app.modules.bookings.router import router as bookings_router
from app.modules.capacity.router import router as capacity_router
from app.modules.cargo.router import router as cargo_router
from app.modules.catalog.router import router as catalog_router
from app.modules.communications.router import router as communications_router
from app.modules.fleet.router import router as fleet_router
from app.modules.identity.router import router as identity_router
from app.modules.journeys.router import router as journeys_router
from app.modules.matching.router import router as matching_router
from app.modules.payments.router import router as payments_router
from app.modules.providers.router import router as providers_router
from app.modules.tracking.router import driver_router, shipments_router

http_logger = configure_json_logging()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_firebase_app()
    yield
    await close_redis()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.rate_limiter = InMemoryRateLimiter(settings.RATE_LIMIT_RPM)

    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    @app.middleware("http")
    async def observability_and_rate_limit(request: Request, call_next):
        start = time.perf_counter()
        path = request.url.path
        if settings.RATE_LIMIT_ENABLED and path not in {"/healthz", "/readyz"}:
            client_ip = request.client.host if request.client else "unknown"
            auth_hint = request.headers.get("Authorization", "")[-16:]
            allowed, retry_after = app.state.rate_limiter.check(f"{client_ip}:{auth_hint}")
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={
                        "error": {
                            "code": "rate_limited",
                            "message": "Too many requests; retry shortly",
                            "correlation_id": getattr(request.state, "correlation_id", None),
                        }
                    },
                )

        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        http_logger.info(
            "http_request",
            extra={
                "correlation_id": getattr(request.state, "correlation_id", None),
                "method": request.method,
                "path": path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    @app.get("/healthz", tags=["System"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "env": settings.APP_ENV}

    @app.get("/readyz", tags=["System"])
    async def readyz(
        db: Annotated[AsyncSession, Depends(get_db)],
    ) -> dict[str, object]:
        await db.execute(text("SELECT 1"))
        return {
            "status": "ready",
            "db": "ok",
            "adapters": {
                "maps": settings.MAPS_PROVIDER,
                "kyc": settings.KYC_PROVIDER,
                "payment": settings.PAYMENT_PROVIDER,
                "settlement": settings.SETTLEMENT_PROVIDER,
                "notifications": settings.NOTIFICATION_PROVIDER,
                "eway_bill": settings.EWAY_BILL_PROVIDER,
                "insurance": settings.INSURANCE_PROVIDER,
            },
        }

    app.include_router(identity_router, prefix=settings.API_V1_PREFIX)
    app.include_router(providers_router, prefix=settings.API_V1_PREFIX)
    app.include_router(fleet_router, prefix=settings.API_V1_PREFIX)
    app.include_router(journeys_router, prefix=settings.API_V1_PREFIX)
    app.include_router(capacity_router, prefix=settings.API_V1_PREFIX)
    app.include_router(cargo_router, prefix=settings.API_V1_PREFIX)
    app.include_router(matching_router, prefix=settings.API_V1_PREFIX)
    app.include_router(bookings_router, prefix=settings.API_V1_PREFIX)
    app.include_router(payments_router, prefix=settings.API_V1_PREFIX)
    app.include_router(catalog_router, prefix=settings.API_V1_PREFIX)
    app.include_router(admin_trust_router, prefix=settings.API_V1_PREFIX)
    app.include_router(trust_router, prefix=settings.API_V1_PREFIX)
    app.include_router(driver_router, prefix=settings.API_V1_PREFIX)
    app.include_router(shipments_router, prefix=settings.API_V1_PREFIX)
    app.include_router(communications_router, prefix=settings.API_V1_PREFIX)
    app.include_router(local_storage_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
