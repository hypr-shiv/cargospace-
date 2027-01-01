from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.redis import close_redis
from app.core.security import init_firebase_app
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

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    @app.get("/healthz", tags=["System"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "env": settings.APP_ENV}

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
    return app


app = create_app()
