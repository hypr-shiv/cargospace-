import asyncio
import uuid

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import Base, get_db
from app.core.security import FirebaseClaims, verify_firebase_token
from app.integrations.factory import get_maps_provider, get_object_storage, get_payment_gateway
from app.main import create_app
from app.modules.capacity.models import CapacityListing
from tests.conftest import FakeMapsProvider, FakeObjectStorage, FakePaymentGateway


async def test_50_concurrent_holds_only_one_succeeds_zero_overbooking(tmp_path):
    db_file = tmp_path / "concurrency_holds.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        poolclass=NullPool,
        connect_args={"timeout": 30},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )

    app = create_app()
    fake_maps = FakeMapsProvider()
    fake_storage = FakeObjectStorage()
    fake_gateway = FakePaymentGateway()

    async def _override_db():
        async with session_factory() as session:
            yield session

    current_uid = {"uid": "fb-admin-conc"}

    async def _override_claims() -> FirebaseClaims:
        return FirebaseClaims(uid=current_uid["uid"], phone_number="+919999999999")

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_maps_provider] = lambda: fake_maps
    app.dependency_overrides[get_object_storage] = lambda: fake_storage
    app.dependency_overrides[get_payment_gateway] = lambda: fake_gateway
    app.dependency_overrides[verify_firebase_token] = _override_claims

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        # 1. Seed admin + approved provider + 14ft truck listing
        from app.modules.identity.models import User

        async with session_factory() as s:
            s.add(User(firebase_uid="fb-admin-conc", role="ADMIN", full_name="Admin"))
            await s.commit()

        current_uid["uid"] = "fb-prov-conc"
        await client.post(
            "/api/v1/auth/sync",
            json={"requested_role": "PROVIDER", "full_name": "Conc Provider"},
        )
        profile = (
            await client.post(
                "/api/v1/providers/apply",
                json={
                    "business_name": "Conc Roadlines",
                    "business_type": "PVT_LTD",
                    "pan_number": "ABCDE1234F",
                    "city": "Indore",
                    "state": "Madhya Pradesh",
                },
            )
        ).json()

        current_uid["uid"] = "fb-admin-conc"
        await client.post(
            f"/api/v1/admin/providers/{profile['id']}/decision",
            json={"decision": "APPROVE", "trust_tier": "TIER_1"},
        )

        current_uid["uid"] = "fb-prov-conc"
        asset = (
            await client.post(
                "/api/v1/assets",
                json={
                    "registration_number": "MP09CC1111",
                    "vehicle_type": "EICHER_14FT",
                    "internal_length_mm": 4250,
                    "internal_width_mm": 2000,
                    "internal_height_mm": 2000,
                    "door_width_mm": 1950,
                    "door_height_mm": 1950,
                    "clearance_mm": 30,
                    "max_payload_grams": 4_500_000,
                    "rc_expiry_date": "2028-12-31",
                    "permit_type": "NATIONAL",
                    "permit_expiry_date": "2028-06-30",
                    "fitness_expiry_date": "2027-12-31",
                    "insurance_expiry_date": "2027-10-31",
                },
            )
        ).json()

        journey = (
            await client.post(
                "/api/v1/journeys",
                json={
                    "asset_id": asset["id"],
                    "origin_name": "Indore, Madhya Pradesh",
                    "destination_name": "Mumbai",
                    "departure_at": "2027-01-20T08:00:00Z",
                    "estimated_arrival_at": "2027-01-20T22:00:00Z",
                },
            )
        ).json()

        listing = (
            await client.post(
                "/api/v1/capacity-listings",
                json={
                    "journey_id": journey["id"],
                    "price_per_kg_paise": 700,
                    "cut_off_at": "2027-01-20T06:00:00Z",
                },
            )
        ).json()

        # 2. Seed a trader with a 3000x1800mm crate (physically fits ONLY ONCE in 4220x1970mm)
        current_uid["uid"] = "fb-trader-conc"
        await client.post(
            "/api/v1/auth/sync",
            json={"requested_role": "TRADER", "full_name": "Conc Trader"},
        )
        cargo = (
            await client.post(
                "/api/v1/cargo-requirements",
                json={
                    "category": "GENERAL",
                    "pickup_name": "Nashik, Maharashtra",
                    "drop_name": "Bhiwandi, Maharashtra",
                    "packages": [
                        {
                            "sku_label": "BigMachinery",
                            "length_mm": 3000,
                            "width_mm": 1800,
                            "height_mm": 1500,
                            "weight_grams": 1_500_000,
                            "quantity": 1,
                            "is_stackable": False,
                            "can_rotate": False,
                        }
                    ],
                },
            )
        ).json()

        # 3. Fire 50 concurrent hold requests for the exact same remaining truck floor!
        async def attempt_hold(idx: int) -> int:
            resp = await client.post(
                "/api/v1/bookings/holds",
                headers={"Idempotency-Key": f"conc-hold-{idx}"},
                json={
                    "listing_id": listing["id"],
                    "cargo_requirement_id": cargo["id"],
                },
            )
            return resp.status_code

        statuses = await asyncio.gather(*(attempt_hold(i) for i in range(50)))

    assert statuses.count(201) == 1
    assert statuses.count(409) == 49
    assert all(code in (201, 409) for code in statuses)

    # Verify DB invariants: zero overbooking
    async with session_factory() as verify_session:
        db_listing = await verify_session.get(CapacityListing, uuid.UUID(listing["id"]))
        assert db_listing is not None
        assert db_listing.allocated_weight_grams == 1_500_000
        assert db_listing.allocated_weight_grams <= db_listing.usable_weight_grams
        assert db_listing.allocated_floor_area_mm2 == 3000 * 1800
        assert db_listing.allocated_floor_area_mm2 <= db_listing.usable_floor_area_mm2

    app.dependency_overrides.clear()
    await engine.dispose()
