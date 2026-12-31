from app.core.security import FirebaseClaims
from tests.conftest import override_firebase_user
from tests.test_phase2_journeys_capacity import _setup_approved_provider_with_asset


async def _sync_trader(client, app, uid: str, name: str):
    override_firebase_user(app, FirebaseClaims(uid=uid, phone_number="+919700000001"))
    res = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "TRADER", "full_name": name},
    )
    assert res.status_code == 200


async def _publish_indore_mumbai_listing(
    client,
    app,
    db_session,
    suffix: str,
    offline_len_mm: int = 1220,
    price_per_kg_paise: int = 600,
):
    uid, asset = await _setup_approved_provider_with_asset(client, app, db_session, suffix)
    override_firebase_user(app, FirebaseClaims(uid=uid))

    journey = (
        await client.post(
            "/api/v1/journeys",
            json={
                "asset_id": asset["id"],
                "origin_name": "Indore, Madhya Pradesh",
                "destination_name": "Mumbai",
                "departure_at": "2027-01-10T08:00:00Z",
                "estimated_arrival_at": "2027-01-10T22:00:00Z",
            },
        )
    ).json()

    listing = (
        await client.post(
            "/api/v1/capacity-listings",
            json={
                "journey_id": journey["id"],
                "price_per_kg_paise": price_per_kg_paise,
                "volumetric_divisor": 5000,
                "accepted_categories": ["AGRI", "FMCG", "GENERAL"],
                "excluded_flags": ["HAZMAT"],
                "cut_off_at": "2027-01-10T06:00:00Z",
                "offline_occupied_length_mm": offline_len_mm,
                "offline_occupied_weight_grams": 1_000_000 if offline_len_mm else 0,
            },
        )
    ).json()
    return listing


async def test_corridor_pickup_drop_order_and_2d_fit_preview(api_client, db_session):
    client, app = api_client
    listing = await _publish_indore_mumbai_listing(client, app, db_session, "m1")

    await _sync_trader(client, app, "fb-trader-m1", "Nashik Onion Exports")

    # 1. Intermediate corridor: Nashik -> Bhiwandi along Indore -> Mumbai route
    cargo_res = await client.post(
        "/api/v1/cargo-requirements",
        json={
            "category": "AGRI",
            "handling_flags": [],
            "pickup_name": "Nashik, Maharashtra",
            "drop_name": "Bhiwandi, Maharashtra",
            "packages": [
                {
                    "sku_label": "Onion Sack",
                    "length_mm": 850,
                    "width_mm": 550,
                    "height_mm": 260,
                    "weight_grams": 50_000,
                    "quantity": 10,
                    "is_stackable": True,
                    "can_rotate": True,
                }
            ],
        },
    )
    assert cargo_res.status_code == 201
    cargo = cargo_res.json()

    search_res = await client.post(
        "/api/v1/matching/search",
        json={"cargo_requirement_id": cargo["id"], "pickup_radius_km": 20, "drop_radius_km": 20},
    )
    assert search_res.status_code == 200
    body = search_res.json()
    assert body["stage1_candidates"] == 1
    assert len(body["matches"]) == 1

    match = body["matches"][0]
    assert match["listing_id"] == listing["id"]
    rects = match["layout_preview"]["rects"]
    # 1 locked offline + candidate blocks placed past x=1220mm
    assert any(r["allocation_type"] == "OFFLINE_OCCUPANCY" and r["is_locked"] for r in rects)
    candidates = [r for r in rects if r["allocation_type"] == "CANDIDATE"]
    assert len(candidates) >= 1
    assert all(r["x_mm"] >= 1220 for r in candidates)

    # 2. Reverse direction (Bhiwandi -> Nashik) MUST NOT match
    rev_cargo = (
        await client.post(
            "/api/v1/cargo-requirements",
            json={
                "category": "AGRI",
                "pickup_name": "Bhiwandi, Maharashtra",
                "drop_name": "Nashik, Maharashtra",
                "packages": [
                    {
                        "sku_label": "Crate",
                        "length_mm": 600,
                        "width_mm": 400,
                        "height_mm": 320,
                        "weight_grams": 20_000,
                        "quantity": 2,
                    }
                ],
            },
        )
    ).json()
    rev_search = (
        await client.post(
            "/api/v1/matching/search",
            json={"cargo_requirement_id": rev_cargo["id"]},
        )
    ).json()
    assert rev_search["matches"] == []


async def test_stage2_2d_pack_rejects_geometry_and_filters_hazmat(api_client, db_session):
    client, app = api_client
    # 3000mm offline locked -> only 1220mm length remains in 4220mm truck (area ~2.4m2)
    await _publish_indore_mumbai_listing(client, app, db_session, "m2", offline_len_mm=3000)
    await _sync_trader(client, app, "fb-trader-m2", "Machinery Trader")

    # 1500x1000mm (1.5m2 < 2.4m2 scalar area!) non-rotatable -> fails 2D geometry!
    awkward_cargo = (
        await client.post(
            "/api/v1/cargo-requirements",
            json={
                "category": "GENERAL",
                "pickup_name": "Nashik, Maharashtra",
                "drop_name": "Bhiwandi, Maharashtra",
                "packages": [
                    {
                        "sku_label": "LongSkid",
                        "length_mm": 1500,
                        "width_mm": 1000,
                        "height_mm": 1000,
                        "weight_grams": 400_000,
                        "quantity": 1,
                        "is_stackable": False,
                        "can_rotate": False,
                    }
                ],
            },
        )
    ).json()
    res = (
        await client.post(
            "/api/v1/matching/search",
            json={"cargo_requirement_id": awkward_cargo["id"]},
        )
    ).json()
    assert res["stage1_candidates"] == 1
    assert res["matches"] == []

    # HAZMAT excluded in Stage 1
    hazmat_cargo = (
        await client.post(
            "/api/v1/cargo-requirements",
            json={
                "category": "GENERAL",
                "handling_flags": ["HAZMAT"],
                "pickup_name": "Nashik, Maharashtra",
                "drop_name": "Bhiwandi, Maharashtra",
                "packages": [
                    {
                        "sku_label": "Box",
                        "length_mm": 500,
                        "width_mm": 500,
                        "height_mm": 500,
                        "weight_grams": 50_000,
                        "quantity": 1,
                    }
                ],
            },
        )
    ).json()
    haz_res = (
        await client.post(
            "/api/v1/matching/search",
            json={"cargo_requirement_id": hazmat_cargo["id"]},
        )
    ).json()
    assert haz_res["stage1_candidates"] == 0


async def test_chargeable_weight_pricing_and_trader_idor(api_client, db_session):
    client, app = api_client
    await _publish_indore_mumbai_listing(
        client, app, db_session, "m3", offline_len_mm=0, price_per_kg_paise=1000
    )

    await _sync_trader(client, app, "fb-trader-a", "Bulky Packaging Co")
    # 100cm x 100cm x 100cm = 1,000,000 cm3 / 5000 = 200 kg volumetric > 40 kg actual!
    bulky = (
        await client.post(
            "/api/v1/cargo-requirements",
            json={
                "category": "FMCG",
                "pickup_name": "Nashik, Maharashtra",
                "drop_name": "Bhiwandi, Maharashtra",
                "packages": [
                    {
                        "sku_label": "EmptyCartons",
                        "length_mm": 1000,
                        "width_mm": 1000,
                        "height_mm": 1000,
                        "weight_grams": 40_000,
                        "quantity": 1,
                        "is_stackable": True,
                    }
                ],
            },
        )
    ).json()

    match_res = (
        await client.post(
            "/api/v1/matching/search",
            json={"cargo_requirement_id": bulky["id"]},
        )
    ).json()
    assert len(match_res["matches"]) == 1
    m = match_res["matches"][0]
    assert m["actual_weight_grams"] == 40_000
    assert m["volumetric_weight_grams"] == 200_000
    assert m["chargeable_weight_grams"] == 200_000
    assert m["estimated_price_paise"] == 200 * 1000

    # IDOR: Trader B cannot search using Trader A's cargo_requirement_id
    await _sync_trader(client, app, "fb-trader-b", "Trader B")
    idor = await client.post(
        "/api/v1/matching/search",
        json={"cargo_requirement_id": bulky["id"]},
    )
    assert idor.status_code == 404
