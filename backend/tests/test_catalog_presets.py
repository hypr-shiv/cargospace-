from app.core.security import FirebaseClaims
from app.modules.catalog.data import TRUCK_PRESETS
from tests.conftest import override_firebase_user
from tests.test_phase2_journeys_capacity import _setup_approved_provider_with_asset


async def test_catalog_truck_lookup_by_name_and_alias(api_client):
    client, _ = api_client

    # Search by alias "chota hathi" -> returns Tata Ace Gold
    res = await client.get("/api/v1/catalog/presets", params={"q": "chota hathi", "kind": "TRUCK"})
    assert res.status_code == 200
    data = res.json()
    assert data["cargo"] == []
    assert len(data["trucks"]) >= 1
    top = data["trucks"][0]
    assert "Tata Ace" in top["model_name"]
    assert top["internal_length_mm"] == 2200
    assert top["max_payload_grams"] == 750_000

    # Search "bolero"
    bolero = (
        await client.get("/api/v1/catalog/presets", params={"q": "bolero", "kind": "TRUCK"})
    ).json()
    assert "Bolero" in bolero["trucks"][0]["model_name"]


async def test_catalog_cargo_lookup_and_door_invariant(api_client):
    client, _ = api_client

    # Search by cargo alias "onion sack"
    res = await client.get("/api/v1/catalog/presets", params={"q": "onion sack", "kind": "CARGO"})
    assert res.status_code == 200
    data = res.json()
    assert data["trucks"] == []
    assert len(data["cargo"]) >= 1
    sack = data["cargo"][0]
    assert sack["weight_grams"] == 50_000
    assert sack["is_stackable"] is True

    # Non-stackable fridge
    fridge = (
        await client.get("/api/v1/catalog/presets", params={"q": "fridge", "kind": "CARGO"})
    ).json()
    assert fridge["cargo"][0]["is_stackable"] is False
    assert fridge["cargo"][0]["can_rotate"] is False

    # Every truck preset satisfies internal/door dimension invariants
    for preset in TRUCK_PRESETS:
        assert preset.door_width_mm <= preset.internal_width_mm
        assert preset.door_height_mm <= preset.internal_height_mm


async def test_register_asset_directly_from_catalog_preset(api_client, db_session):
    client, app = api_client
    uid, _ = await _setup_approved_provider_with_asset(client, app, db_session, "cat1")
    override_firebase_user(app, FirebaseClaims(uid=uid))

    preset = (
        await client.get("/api/v1/catalog/presets", params={"q": "32ft mxl", "kind": "TRUCK"})
    ).json()["trucks"][0]

    asset_res = await client.post(
        "/api/v1/assets",
        json={
            "registration_number": "MH15ZZ9999",
            "vehicle_type": preset["vehicle_type"],
            "internal_length_mm": preset["internal_length_mm"],
            "internal_width_mm": preset["internal_width_mm"],
            "internal_height_mm": preset["internal_height_mm"],
            "door_width_mm": preset["door_width_mm"],
            "door_height_mm": preset["door_height_mm"],
            "clearance_mm": preset["clearance_mm"],
            "max_payload_grams": preset["max_payload_grams"],
            "rc_expiry_date": "2028-12-31",
            "permit_type": "NATIONAL",
            "permit_expiry_date": "2028-06-30",
            "fitness_expiry_date": "2027-12-31",
            "insurance_expiry_date": "2027-10-31",
        },
    )
    assert asset_res.status_code == 201
    created = asset_res.json()
    assert created["internal_length_mm"] == 9754
    assert created["max_payload_grams"] == 15_000_000
