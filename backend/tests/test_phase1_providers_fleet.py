from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import FirebaseClaims
from app.modules.identity.models import User
from tests.conftest import override_firebase_user


async def _sync_provider(client, app, uid: str, name: str):
    override_firebase_user(app, FirebaseClaims(uid=uid, phone_number="+919900112233", name=name))
    res = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "PROVIDER", "full_name": name},
    )
    assert res.status_code == 200


async def _create_admin(db_session: AsyncSession, uid: str = "fb-admin-1") -> None:
    admin = User(firebase_uid=uid, role="ADMIN", full_name="Platform Admin", is_active=True)
    db_session.add(admin)
    await db_session.commit()


async def test_provider_onboarding_presign_admin_approval_and_fleet(api_client, db_session):
    client, app = api_client
    await _create_admin(db_session)
    await _sync_provider(client, app, "fb-provider-1", "Malwa Roadlines")

    # 1. Apply for provider KYC
    apply_res = await client.post(
        "/api/v1/providers/apply",
        json={
            "business_name": "Malwa Roadlines",
            "business_type": "PROPRIETORSHIP",
            "pan_number": "abcde1234f",
            "gstin": "23abcde1234f1z5",
            "city": "Indore",
            "state": "Madhya Pradesh",
            "submit_for_review": True,
        },
    )
    assert apply_res.status_code == 200
    profile = apply_res.json()
    assert profile["verification_status"] == "PENDING_REVIEW"
    assert profile["pan_number"] == "ABCDE1234F"
    assert len(profile["history"]) == 1

    # 2. Presign document upload (pre-signed private MinIO/S3 URL)
    presign_res = await client.post(
        "/api/v1/providers/documents/presign",
        json={
            "doc_type": "PAN",
            "file_name": "pan card.jpg",
            "content_type": "image/jpeg",
        },
    )
    assert presign_res.status_code == 200
    presign = presign_res.json()
    assert presign["upload_url"].startswith("https://minio.local/presigned-put/")
    assert f"providers/{profile['id']}/pan/" in presign["object_key"]

    # 3. Unapproved provider cannot register a truck yet
    blocked_asset = await client.post(
        "/api/v1/assets",
        json={
            "registration_number": "MP09AB1234",
            "vehicle_type": "EICHER_14FT",
            "internal_length_mm": 4250,
            "internal_width_mm": 2000,
            "internal_height_mm": 2000,
            "door_width_mm": 1950,
            "door_height_mm": 1950,
            "clearance_mm": 30,
            "max_payload_grams": 4500000,
            "rc_expiry_date": "2028-12-31",
            "permit_type": "NATIONAL",
            "permit_expiry_date": "2028-06-30",
            "fitness_expiry_date": "2027-12-31",
            "insurance_expiry_date": "2027-10-31",
        },
    )
    assert blocked_asset.status_code == 403

    # 4. Non-admin cannot view admin pending queue
    forbidden_admin = await client.get("/api/v1/admin/providers/pending")
    assert forbidden_admin.status_code == 403

    # 5. Admin inspects pending queue and approves Tier 1
    override_firebase_user(app, FirebaseClaims(uid="fb-admin-1", email="admin@cargoshare.in"))
    pending_res = await client.get("/api/v1/admin/providers/pending")
    assert pending_res.status_code == 200
    pending_list = pending_res.json()
    assert len(pending_list) == 1
    assert pending_list[0]["documents"][0]["download_url"].startswith(
        "https://minio.local/presigned-get/"
    )

    approve_res = await client.post(
        f"/api/v1/admin/providers/{profile['id']}/decision",
        json={"decision": "APPROVE", "trust_tier": "TIER_1", "notes": "PAN and docs verified"},
    )
    assert approve_res.status_code == 200
    approved = approve_res.json()
    assert approved["verification_status"] == "APPROVED"
    assert approved["trust_tier"] == "TIER_1"
    assert approved["documents"][0]["status"] == "VERIFIED"
    assert len(approved["history"]) == 2

    # 6. Approved provider registers truck
    override_firebase_user(app, FirebaseClaims(uid="fb-provider-1"))
    asset_res = await client.post(
        "/api/v1/assets",
        json={
            "registration_number": "MP 09 AB 1234",
            "vehicle_type": "EICHER_14FT",
            "internal_length_mm": 4250,
            "internal_width_mm": 2000,
            "internal_height_mm": 2000,
            "door_width_mm": 1950,
            "door_height_mm": 1950,
            "clearance_mm": 30,
            "max_payload_grams": 4500000,
            "rc_expiry_date": "2028-12-31",
            "permit_type": "NATIONAL",
            "permit_expiry_date": "2028-06-30",
            "fitness_expiry_date": "2027-12-31",
            "insurance_expiry_date": "2027-10-31",
        },
    )
    assert asset_res.status_code == 201
    asset = asset_res.json()
    assert asset["registration_number"] == "MP09AB1234"


async def test_idor_prevents_accessing_or_editing_other_provider_assets(api_client, db_session):
    client, app = api_client
    await _create_admin(db_session)

    # Setup Provider A (approved with 1 truck)
    await _sync_provider(client, app, "fb-provider-a", "Provider A")
    p_a = (
        await client.post(
            "/api/v1/providers/apply",
            json={
                "business_name": "Provider A Logistics",
                "business_type": "PVT_LTD",
                "pan_number": "AAAAA1111A",
                "city": "Pune",
                "state": "Maharashtra",
            },
        )
    ).json()

    override_firebase_user(app, FirebaseClaims(uid="fb-admin-1"))
    await client.post(
        f"/api/v1/admin/providers/{p_a['id']}/decision",
        json={"decision": "APPROVE", "trust_tier": "TIER_1"},
    )

    override_firebase_user(app, FirebaseClaims(uid="fb-provider-a"))
    asset_a = (
        await client.post(
            "/api/v1/assets",
            json={
                "registration_number": "MH12CD5678",
                "vehicle_type": "TRUCK_20FT",
                "internal_length_mm": 6100,
                "internal_width_mm": 2250,
                "internal_height_mm": 2250,
                "door_width_mm": 2200,
                "door_height_mm": 2200,
                "max_payload_grams": 9000000,
                "rc_expiry_date": "2028-12-31",
                "permit_type": "NATIONAL",
                "permit_expiry_date": "2028-06-30",
                "fitness_expiry_date": "2027-12-31",
                "insurance_expiry_date": "2027-10-31",
            },
        )
    ).json()

    # Setup Provider B (also approved)
    await _sync_provider(client, app, "fb-provider-b", "Provider B")
    p_b = (
        await client.post(
            "/api/v1/providers/apply",
            json={
                "business_name": "Provider B Logistics",
                "business_type": "LLP",
                "pan_number": "BBBBB2222B",
                "city": "Surat",
                "state": "Gujarat",
            },
        )
    ).json()

    override_firebase_user(app, FirebaseClaims(uid="fb-admin-1"))
    await client.post(
        f"/api/v1/admin/providers/{p_b['id']}/decision",
        json={"decision": "APPROVE", "trust_tier": "TIER_1"},
    )

    # Provider B tries IDOR access on Provider A's asset
    override_firebase_user(app, FirebaseClaims(uid="fb-provider-b"))
    list_b = await client.get("/api/v1/assets")
    assert list_b.status_code == 200
    assert list_b.json() == []

    get_idor = await client.get(f"/api/v1/assets/{asset_a['id']}")
    assert get_idor.status_code == 404

    patch_idor = await client.patch(
        f"/api/v1/assets/{asset_a['id']}",
        json={"max_payload_grams": 1000},
    )
    assert patch_idor.status_code == 404


async def test_rejection_requires_notes_and_allows_resubmit(api_client, db_session):
    client, app = api_client
    await _create_admin(db_session)
    await _sync_provider(client, app, "fb-provider-rej", "Reject Test")

    profile = (
        await client.post(
            "/api/v1/providers/apply",
            json={
                "business_name": "Reject Test Transport",
                "business_type": "INDIVIDUAL",
                "pan_number": "CCCCC3333C",
                "city": "Jaipur",
                "state": "Rajasthan",
            },
        )
    ).json()

    override_firebase_user(app, FirebaseClaims(uid="fb-admin-1"))
    no_notes = await client.post(
        f"/api/v1/admin/providers/{profile['id']}/decision",
        json={"decision": "REJECT"},
    )
    assert no_notes.status_code == 422

    rej = await client.post(
        f"/api/v1/admin/providers/{profile['id']}/decision",
        json={"decision": "REJECT", "notes": "Blurry PAN image"},
    )
    assert rej.status_code == 200
    assert rej.json()["verification_status"] == "REJECTED"
    assert rej.json()["rejection_reason"] == "Blurry PAN image"

    # Provider can resubmit after rejection
    override_firebase_user(app, FirebaseClaims(uid="fb-provider-rej"))
    resubmit = await client.post(
        "/api/v1/providers/apply",
        json={
            "business_name": "Reject Test Transport",
            "business_type": "INDIVIDUAL",
            "pan_number": "CCCCC3333C",
            "city": "Jaipur",
            "state": "Rajasthan",
            "submit_for_review": True,
        },
    )
    assert resubmit.status_code == 200
    assert resubmit.json()["verification_status"] == "PENDING_REVIEW"
