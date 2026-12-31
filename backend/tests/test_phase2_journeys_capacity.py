import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import FirebaseClaims
from app.modules.capacity.models import CapacityListing
from app.modules.identity.models import User
from tests.conftest import override_firebase_user


async def _setup_approved_provider_with_asset(client, app, db_session: AsyncSession, suffix: str):
    existing_admin = await db_session.scalar(
        select(User).where(User.firebase_uid == "fb-admin")
    )
    if existing_admin is None:
        db_session.add(
            User(firebase_uid="fb-admin", role="ADMIN", full_name="Admin", is_active=True)
        )
        await db_session.commit()

    uid = f"fb-prov-{suffix}"
    override_firebase_user(app, FirebaseClaims(uid=uid, phone_number="+919800000001"))
    await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "PROVIDER", "full_name": f"Prov {suffix}"},
    )
    profile = (
        await client.post(
            "/api/v1/providers/apply",
            json={
                "business_name": f"Logistics {suffix}",
                "business_type": "PVT_LTD",
                "pan_number": "ABCDE1234F",
                "city": "Indore",
                "state": "Madhya Pradesh",
            },
        )
    ).json()

    override_firebase_user(app, FirebaseClaims(uid="fb-admin"))
    await client.post(
        f"/api/v1/admin/providers/{profile['id']}/decision",
        json={"decision": "APPROVE", "trust_tier": "TIER_1"},
    )

    override_firebase_user(app, FirebaseClaims(uid=uid))
    asset = (
        await client.post(
            "/api/v1/assets",
            json={
                "registration_number": f"MP09XX{suffix.upper()}1",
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
    return uid, asset


async def test_journey_geocode_cache_and_capacity_offline_lock(api_client, db_session):
    client, app = api_client
    uid, asset = await _setup_approved_provider_with_asset(client, app, db_session, "p2a")
    override_firebase_user(app, FirebaseClaims(uid=uid))

    # 1. Create interstate journey (calls geocode twice)
    j1_res = await client.post(
        "/api/v1/journeys",
        json={
            "asset_id": asset["id"],
            "origin_name": "Indore, Madhya Pradesh",
            "destination_name": "Bhiwandi, Maharashtra",
            "departure_at": "2026-12-28T08:00:00Z",
            "estimated_arrival_at": "2026-12-28T18:00:00Z",
        },
    )
    assert j1_res.status_code == 201
    j1 = j1_res.json()
    assert j1["distance_meters"] == 580_000
    assert len(j1["route_coords"]) == 3
    assert app.state.fake_maps.geocode_calls == 2

    # 2. Second journey on same cities hits geocode_cache (0 new geocode calls!)
    j2_res = await client.post(
        "/api/v1/journeys",
        json={
            "asset_id": asset["id"],
            "origin_name": "  indore,   madhya pradesh ",
            "destination_name": "Bhiwandi, Maharashtra",
            "departure_at": "2026-12-29T08:00:00Z",
            "estimated_arrival_at": "2026-12-29T18:00:00Z",
        },
    )
    assert j2_res.status_code == 201
    assert app.state.fake_maps.geocode_calls == 2

    # 3. Publish capacity with 1220mm (~4ft) offline cargo locked at cab
    cap_res = await client.post(
        "/api/v1/capacity-listings",
        json={
            "journey_id": j1["id"],
            "price_per_kg_paise": 600,
            "cut_off_at": "2026-12-28T07:00:00Z",
            "offline_occupied_length_mm": 1220,
            "offline_occupied_weight_grams": 1_000_000,
        },
    )
    assert cap_res.status_code == 201
    cap = cap_res.json()
    eff_l = 4250 - 30
    eff_w = 2000 - 30
    assert cap["usable_floor_area_mm2"] == eff_l * eff_w
    assert cap["allocated_floor_area_mm2"] == 1220 * eff_w
    assert cap["remaining_weight_grams"] == 3_500_000

    # 4. Layout endpoint returns locked OFFLINE_OCCUPANCY rect at x_mm = 0
    layout_res = await client.get(f"/api/v1/capacity-listings/{cap['id']}/layout")
    assert layout_res.status_code == 200
    layout = layout_res.json()
    assert len(layout["rects"]) == 1
    rect = layout["rects"][0]
    assert rect["allocation_type"] == "OFFLINE_OCCUPANCY"
    assert rect["x_mm"] == 0
    assert rect["y_mm"] == 0
    assert rect["length_mm"] == 1220
    assert rect["width_mm"] == eff_w
    assert rect["is_locked"] is True


async def test_journey_and_capacity_idor_and_validation_guards(api_client, db_session):
    client, app = api_client
    uid_a, asset_a = await _setup_approved_provider_with_asset(client, app, db_session, "p2b")
    uid_b, _ = await _setup_approved_provider_with_asset(client, app, db_session, "p2c")

    # Provider B cannot create journey using Provider A's asset
    override_firebase_user(app, FirebaseClaims(uid=uid_b))
    idor_j = await client.post(
        "/api/v1/journeys",
        json={
            "asset_id": asset_a["id"],
            "origin_name": "Delhi",
            "destination_name": "Mumbai",
            "departure_at": "2026-12-28T08:00:00Z",
            "estimated_arrival_at": "2026-12-29T08:00:00Z",
        },
    )
    assert idor_j.status_code == 404

    override_firebase_user(app, FirebaseClaims(uid=uid_a))
    j_a = (
        await client.post(
            "/api/v1/journeys",
            json={
                "asset_id": asset_a["id"],
                "origin_name": "Delhi",
                "destination_name": "Mumbai",
                "departure_at": "2026-12-28T08:00:00Z",
                "estimated_arrival_at": "2026-12-29T08:00:00Z",
            },
        )
    ).json()

    # Cut-off after departure is rejected
    bad_cutoff = await client.post(
        "/api/v1/capacity-listings",
        json={
            "journey_id": j_a["id"],
            "price_per_kg_paise": 500,
            "cut_off_at": "2026-12-28T09:00:00Z",
        },
    )
    assert bad_cutoff.status_code == 422

    # Offline length > effective length is rejected
    bad_len = await client.post(
        "/api/v1/capacity-listings",
        json={
            "journey_id": j_a["id"],
            "price_per_kg_paise": 500,
            "cut_off_at": "2026-12-28T07:00:00Z",
            "offline_occupied_length_mm": 5000,
        },
    )
    assert bad_len.status_code == 422


async def test_db_check_constraint_rejects_overallocation(api_client, db_session):
    client, app = api_client
    uid, asset = await _setup_approved_provider_with_asset(client, app, db_session, "p2d")
    override_firebase_user(app, FirebaseClaims(uid=uid))

    journey = (
        await client.post(
            "/api/v1/journeys",
            json={
                "asset_id": asset["id"],
                "origin_name": "Delhi",
                "destination_name": "Mumbai",
                "departure_at": "2026-12-28T08:00:00Z",
                "estimated_arrival_at": "2026-12-29T08:00:00Z",
            },
        )
    ).json()

    listing_res = (
        await client.post(
            "/api/v1/capacity-listings",
            json={
                "journey_id": journey["id"],
                "price_per_kg_paise": 500,
                "cut_off_at": "2026-12-28T07:00:00Z",
            },
        )
    ).json()

    db_listing = await db_session.get(CapacityListing, uuid.UUID(listing_res["id"]))
    assert db_listing is not None
    db_listing.allocated_weight_grams = db_listing.usable_weight_grams + 1

    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()
