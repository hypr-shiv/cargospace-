import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.core.security import FirebaseClaims, verify_firebase_token
from app.integrations.base import (
    GatewayOrderResult,
    GatewayRefundResult,
    GeocodeResult,
    ParsedWebhookEvent,
    PresignedUpload,
    RouteResult,
)
from app.integrations.factory import (
    get_maps_provider,
    get_notification_sender,
    get_object_storage,
    get_payment_gateway,
)
from app.integrations.notifications.console import DevConsoleNotificationSender
from app.main import create_app
from app.modules.admin_trust.models import Dispute, Review  # noqa: F401
from app.modules.bookings.models import Booking, BookingStatusHistory  # noqa: F401
from app.modules.capacity.models import (  # noqa: F401
    CapacityAllocation,
    CapacityFloorRect,
    CapacityListing,
)
from app.modules.cargo.models import CargoPackage, CargoRequirement  # noqa: F401
from app.modules.communications.models import Message  # noqa: F401
from app.modules.fleet.models import TransportAsset  # noqa: F401
from app.modules.identity.models import User  # noqa: F401
from app.modules.journeys.models import GeocodeCache, Journey  # noqa: F401
from app.modules.payments.models import (  # noqa: F401
    PaymentLedger,
    PaymentOrder,
    Refund,
    SettlementRecord,
    WebhookEvent,
)
from app.modules.providers.models import (  # noqa: F401
    ProviderDocument,
    ProviderProfile,
    VerificationHistory,
)
from app.modules.tracking.models import (  # noqa: F401
    DeliveryProof,
    PickupVerification,
    ShipmentMilestone,
)


class FakeObjectStorage:
    def __init__(self) -> None:
        self.stored_objects: dict[str, bytes] = {}

    async def create_presigned_upload(
        self,
        object_key: str,
        content_type: str,
        expires_seconds: int = 300,
    ) -> PresignedUpload:
        return PresignedUpload(
            upload_url=f"https://minio.local/presigned-put/{object_key}?exp={expires_seconds}",
            object_key=object_key,
            expires_in_seconds=expires_seconds,
        )

    async def create_presigned_download(
        self,
        object_key: str,
        expires_seconds: int = 300,
    ) -> str:
        return f"https://minio.local/presigned-get/{object_key}?exp={expires_seconds}"

    async def put_bytes(
        self,
        object_key: str,
        data: bytes,
        content_type: str,
    ) -> str:
        self.stored_objects[object_key] = data
        return object_key


class FakeMapsProvider:
    def __init__(self) -> None:
        self.geocode_calls = 0
        self.route_calls = 0
        self._coords = {
            "indore, madhya pradesh": (22.7196, 75.8577),
            "nashik, maharashtra": (19.9975, 73.7898),
            "bhiwandi, maharashtra": (19.2813, 73.0483),
            "delhi": (28.6139, 77.2090),
            "mumbai": (19.0760, 72.8777),
        }

    async def geocode(self, query: str) -> GeocodeResult:
        self.geocode_calls += 1
        key = " ".join(query.strip().lower().split())
        lat, lng = self._coords.get(key, (21.1458, 79.0882))
        return GeocodeResult(lat=lat, lng=lng, formatted_address=query.strip())

    async def get_route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
    ) -> RouteResult:
        self.route_calls += 1
        o_lat, o_lng = origin
        d_lat, d_lng = destination
        # Indore -> Mumbai highway passes near Nashik and Bhiwandi
        if abs(o_lat - 22.7196) < 0.1 and abs(d_lat - 19.0760) < 0.1:
            coords = [
                [o_lng, o_lat],
                [73.7898, 19.9975],  # Nashik
                [73.0483, 19.2813],  # Bhiwandi
                [d_lng, d_lat],
            ]
        else:
            mid_lat = round((o_lat + d_lat) / 2, 4)
            mid_lng = round((o_lng + d_lng) / 2, 4)
            coords = [[o_lng, o_lat], [mid_lng, mid_lat], [d_lng, d_lat]]
        wkt = ", ".join(f"{lng} {lat}" for lng, lat in coords)
        return RouteResult(
            route_coords=coords,
            route_wkt=f"LINESTRING({wkt})",
            distance_meters=580_000,
            duration_seconds=36_000,
        )


class FakePaymentGateway:
    provider_name = "razorpay"

    def __init__(self, webhook_secret: str = "test-webhook-secret") -> None:
        self.webhook_secret = webhook_secret
        self._seq = 0
        self.refund_calls: list[dict] = []

    async def create_order(
        self,
        amount_paise: int,
        receipt: str,
        expire_by_epoch: int,
        notes: dict[str, str] | None = None,
    ) -> GatewayOrderResult:
        self._seq += 1
        return GatewayOrderResult(
            gateway_provider=self.provider_name,
            gateway_order_id=f"order_fake_{self._seq}",
            amount_paise=amount_paise,
            currency="INR",
            checkout_key="rzp_test_fake",
        )

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        import hashlib
        import hmac

        expected = hmac.new(
            self.webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature.strip())

    def parse_webhook_event(self, payload: dict) -> ParsedWebhookEvent:
        entity = payload["payload"]["payment"]["entity"]
        return ParsedWebhookEvent(
            event_id=payload["event_id"],
            event_type=payload["event"],
            gateway_order_id=entity["order_id"],
            gateway_payment_id=entity["id"],
            amount_paise=entity["amount"],
        )

    async def create_refund(
        self,
        gateway_payment_id: str,
        amount_paise: int,
        idempotency_key: str,
    ) -> GatewayRefundResult:
        self._seq += 1
        ref_id = f"rfnd_fake_{self._seq}"
        self.refund_calls.append(
            {
                "payment_id": gateway_payment_id,
                "amount_paise": amount_paise,
                "idempotency_key": idempotency_key,
                "refund_id": ref_id,
            }
        )
        return GatewayRefundResult(gateway_refund_id=ref_id, status="PROCESSED")


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def api_client(db_session: AsyncSession):
    app = create_app()
    fake_storage = FakeObjectStorage()
    fake_maps = FakeMapsProvider()
    fake_gateway = FakePaymentGateway()
    fake_notifications = DevConsoleNotificationSender()

    async def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_object_storage] = lambda: fake_storage
    app.dependency_overrides[get_maps_provider] = lambda: fake_maps
    app.dependency_overrides[get_payment_gateway] = lambda: fake_gateway
    app.dependency_overrides[get_notification_sender] = lambda: fake_notifications
    app.state.fake_storage = fake_storage
    app.state.fake_maps = fake_maps
    app.state.fake_gateway = fake_gateway
    app.state.fake_notifications = fake_notifications

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client, app

    app.dependency_overrides.clear()


def override_firebase_user(app, claims: FirebaseClaims) -> None:
    async def _override_claims() -> FirebaseClaims:
        return claims

    app.dependency_overrides[verify_firebase_token] = _override_claims
