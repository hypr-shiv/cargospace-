import hashlib
import hmac
import json
import uuid

from sqlalchemy import select

from app.core.security import FirebaseClaims
from app.modules.capacity.models import CapacityFloorRect
from app.modules.payments.models import SettlementRecord
from tests.conftest import override_firebase_user
from tests.test_phase3_cargo_matching import _publish_indore_mumbai_listing, _sync_trader
from tests.test_phase4_bookings_payments import _create_cargo


def _sign(body: bytes, secret: str = "test-webhook-secret") -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def _assert_no_financial_keys(obj: object) -> None:
    forbidden = ("paise", "amount", "price", "fee", "payout", "revenue", "ledger")
    if isinstance(obj, dict):
        for k, v in obj.items():
            assert not any(f in k.lower() for f in forbidden), f"Unexpected financial key: {k}"
            _assert_no_financial_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_financial_keys(item)


async def test_phase5_full_execution_lifecycle_driver_isolation_and_trust(api_client, db_session):
    client, app = api_client

    # 1. Provider publishes Indore -> Mumbai listing (returns approved provider + listing)
    listing = await _publish_indore_mumbai_listing(
        client, app, db_session, "p5full", offline_len_mm=0, price_per_kg_paise=1000
    )
    journey_id = listing["journey_id"]
    provider_id = listing["provider_id"]

    # 2. Register Driver user & assign Driver to Journey as Provider
    override_firebase_user(
        app,
        FirebaseClaims(
            uid="fb-driver-p5",
            phone_number="+919900001122",
            email="driver.p5@cargoshare.in",
            name="Ramesh Driver",
        ),
    )
    drv_sync = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "DRIVER", "full_name": "Ramesh Driver"},
    )
    assert drv_sync.status_code == 200
    driver_user = drv_sync.json()["user"]

    # Switch back to Provider to assign driver
    override_firebase_user(
        app,
        FirebaseClaims(uid="fb-prov-p5full", email="p5full@cargoshare.in"),
    )
    assign_res = await client.post(
        f"/api/v1/journeys/{journey_id}/assign-driver",
        json={"driver_identifier": "+919900001122"},
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["driver_user_id"] == driver_user["id"]

    # 3. Trader creates cargo, acquires hold, pays -> CONFIRMED + LR PDF/QR generated
    await _sync_trader(client, app, "fb-trader-p5full", "Trader P5")
    cargo = await _create_cargo(client)
    hold = await client.post(
        "/api/v1/bookings/holds",
        headers={"Idempotency-Key": "idemp-p5-full"},
        json={"listing_id": listing["id"], "cargo_requirement_id": cargo["id"]},
    )
    assert hold.status_code == 201
    booking = hold.json()

    order = (
        await client.post("/api/v1/payments/orders", json={"booking_id": booking["id"]})
    ).json()
    wh_body = json.dumps(
        {
            "event_id": "evt_p5_full",
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_p5_full",
                        "order_id": order["gateway_order_id"],
                        "amount": order["amount_paise"],
                    }
                }
            },
        }
    ).encode("utf-8")
    wh_res = await client.post(
        "/api/v1/payments/webhooks/razorpay",
        content=wh_body,
        headers={"X-Razorpay-Signature": _sign(wh_body)},
    )
    assert wh_res.status_code == 200
    assert wh_res.json()["booking_status"] == "CONFIRMED"

    # Verify LR PDF & QR token
    lr_meta = await client.get(f"/api/v1/bookings/{booking['id']}/lr")
    assert lr_meta.status_code == 200
    lr_json = lr_meta.json()
    assert lr_json["booking_code"] == booking["booking_code"]
    assert lr_json["lr_object_key"] in app.state.fake_storage.stored_objects

    lr_pdf = await client.get(f"/api/v1/bookings/{booking['id']}/lr/pdf")
    assert lr_pdf.status_code == 200
    assert lr_pdf.content.startswith(b"%PDF-1.4")

    # 4. Driver views assigned journeys + manifest (strictly zero financial fields!)
    override_firebase_user(
        app,
        FirebaseClaims(uid="fb-driver-p5", phone_number="+919900001122"),
    )
    drv_journeys = await client.get("/api/v1/driver/journeys")
    assert drv_journeys.status_code == 200
    assert len(drv_journeys.json()) == 1
    _assert_no_financial_keys(drv_journeys.json())

    manifest = await client.get(f"/api/v1/driver/journeys/{journey_id}/manifest")
    assert manifest.status_code == 200
    manifest_data = manifest.json()
    assert len(manifest_data["bookings"]) == 1
    assert manifest_data["bookings"][0]["booking_id"] == booking["id"]
    _assert_no_financial_keys(manifest_data)

    # Driver cannot download financial LR endpoint
    lr_forbidden = await client.get(f"/api/v1/bookings/{booking['id']}/lr")
    assert lr_forbidden.status_code == 403

    # 5. Driver presigns photo + verifies QR pickup with >5% variance -> LOADED & locked slots
    presign = await client.post(
        "/api/v1/driver/media/presign",
        json={
            "media_type": "PICKUP_PHOTO",
            "booking_id": booking["id"],
            "file_name": "load-1.jpg",
            "content_type": "image/jpeg",
        },
    )
    assert presign.status_code == 200

    # Wrong QR rejected
    bad_qr = await client.post(
        f"/api/v1/driver/bookings/{booking['id']}/pickup-verify",
        json={
            "qr_code": "WRONG-QR",
            "actual_weight_grams": 1_000_000,
            "photo_keys": [presign.json()["object_key"]],
        },
    )
    assert bad_qr.status_code == 422

    # Valid QR + 8% heavier weight triggers tolerance_exceeded=True
    pickup_res = await client.post(
        f"/api/v1/driver/bookings/{booking['id']}/pickup-verify",
        json={
            "qr_code": lr_json["qr_payload"],
            "actual_weight_grams": 1_080_000,
            "photo_keys": [presign.json()["object_key"]],
            "notes": "Loaded cleanly against bulkhead",
        },
    )
    assert pickup_res.status_code == 201
    assert pickup_res.json()["tolerance_exceeded"] is True
    assert pickup_res.json()["weight_variance_pct"] == 8.0
    _assert_no_financial_keys(pickup_res.json())

    rects = (
        await db_session.scalars(
            select(CapacityFloorRect).where(
                CapacityFloorRect.listing_id == uuid.UUID(listing["id"])
            )
        )
    ).all()
    assert len(rects) >= 1
    assert all(r.is_locked for r in rects)

    # 6. Transit milestone + Chat SSE + POD OTP -> DELIVERED + T+1 settlement
    ms_res = await client.post(
        f"/api/v1/shipments/{booking['id']}/milestones",
        json={
            "milestone_type": "IN_TRANSIT",
            "location_name": "Igatpuri Toll Plaza, Maharashtra",
            "lat": 19.696,
            "lng": 73.562,
            "notes": "Crossed Nashik corridor smoothly",
        },
    )
    assert ms_res.status_code == 201

    otp_send = await client.post(
        f"/api/v1/shipments/{booking['id']}/pod/send-otp",
        json={"recipient_name": "Bhiwandi Warehouse Receiver"},
    )
    assert otp_send.status_code == 200
    otp_code = otp_send.json()["dev_otp_preview"]
    assert otp_code and len(otp_code) == 6
    assert any(
        m.channel == "POD_OTP_DEV" and otp_code in m.body
        for m in app.state.fake_notifications.sent_messages
    )

    wrong_otp = await client.post(
        f"/api/v1/shipments/{booking['id']}/pod/verify",
        json={"otp_code": "000000", "pod_photo_keys": []},
    )
    assert wrong_otp.status_code == 422

    pod_ok = await client.post(
        f"/api/v1/shipments/{booking['id']}/pod/verify",
        json={
            "otp_code": otp_code,
            "pod_photo_keys": [presign.json()["object_key"]],
            "notes": "Handed over intact",
        },
    )
    assert pod_ok.status_code == 200
    assert pod_ok.json()["verified_at"] is not None

    settlement = await db_session.scalar(
        select(SettlementRecord).where(
            SettlementRecord.booking_id == uuid.UUID(booking["id"])
        )
    )
    assert settlement is not None
    assert settlement.status == "SCHEDULED"

    # 7. Chat message + SSE endpoint
    chat_post = await client.post(
        f"/api/v1/bookings/{booking['id']}/messages",
        json={"body": "Truck arrived at Bhiwandi gate 3"},
    )
    assert chat_post.status_code == 201

    sse_res = await client.get(f"/api/v1/bookings/{booking['id']}/messages/stream?once=true")
    assert sse_res.status_code == 200
    assert "event: connected" in sse_res.text

    # 8. Trader checks tracking timeline, leaves Review, opens Dispute, Admin refunds
    await _sync_trader(client, app, "fb-trader-p5full", "Trader P5")
    tracking = await client.get(f"/api/v1/shipments/{booking['id']}/tracking")
    assert tracking.status_code == 200
    t_json = tracking.json()
    assert t_json["status"] == "DELIVERED"
    assert len(t_json["milestones"]) == 3  # LOADED, IN_TRANSIT, DELIVERED
    assert t_json["settlement_status"] == "SCHEDULED"

    review_res = await client.post(
        f"/api/v1/bookings/{booking['id']}/reviews",
        json={"rating": 5, "comment": "On-time Pan-India delivery!"},
    )
    assert review_res.status_code == 201

    rev_list = await client.get(f"/api/v1/providers/{provider_id}/reviews")
    assert rev_list.status_code == 200
    assert len(rev_list.json()) == 1

    dispute_res = await client.post(
        f"/api/v1/bookings/{booking['id']}/disputes",
        json={
            "reason": "Outer carton moisture",
            "description": "One pallet top wrap had rain splash near tailgate",
        },
    )
    assert dispute_res.status_code == 201
    dispute = dispute_res.json()
    assert dispute["status"] == "OPEN"

    await db_session.refresh(settlement)
    assert settlement.status == "ON_HOLD_DISPUTE"

    # Admin resolves dispute with partial refund -> triggers refund gateway
    override_firebase_user(app, FirebaseClaims(uid="fb-admin-p5full"))
    from app.modules.identity.models import User

    db_session.add(
        User(firebase_uid="fb-admin-p5full", role="ADMIN", full_name="Ops Admin")
    )
    await db_session.commit()

    resolve_res = await client.post(
        f"/api/v1/admin/disputes/{dispute['id']}/resolve",
        json={
            "resolution": "REFUND_TRADER",
            "refund_amount_paise": 25000,
            "resolution_notes": "Partial moisture damage compensation approved",
        },
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["status"] == "RESOLVED_REFUND"
    assert len(app.state.fake_gateway.refund_calls) == 1
    assert app.state.fake_gateway.refund_calls[0]["amount_paise"] == 25000
