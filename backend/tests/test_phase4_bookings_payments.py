import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.security import FirebaseClaims
from app.modules.capacity.models import CapacityAllocation, CapacityListing
from app.workers.hold_sweeper import sweep_expired_holds
from tests.conftest import override_firebase_user
from tests.test_phase3_cargo_matching import _publish_indore_mumbai_listing, _sync_trader


def _sign(body: bytes, secret: str = "test-webhook-secret") -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


async def _create_cargo(client, pickup="Nashik, Maharashtra", drop="Bhiwandi, Maharashtra"):
    res = await client.post(
        "/api/v1/cargo-requirements",
        json={
            "category": "GENERAL",
            "pickup_name": pickup,
            "drop_name": drop,
            "packages": [
                {
                    "sku_label": "MachinerySkid",
                    "length_mm": 2200,
                    "width_mm": 1800,
                    "height_mm": 1500,
                    "weight_grams": 1_000_000,
                    "quantity": 1,
                    "is_stackable": False,
                    "can_rotate": False,
                }
            ],
        },
    )
    assert res.status_code == 201
    return res.json()


async def test_hold_payment_webhook_dedup_and_ledger(api_client, db_session):
    client, app = api_client
    listing = await _publish_indore_mumbai_listing(
        client, app, db_session, "p4a", offline_len_mm=0, price_per_kg_paise=1000
    )

    await _sync_trader(client, app, "fb-trader-p4a", "Trader P4A")
    cargo = await _create_cargo(client)

    # 1. Acquire hold with Idempotency-Key (retry returns exact same hold)
    h1 = await client.post(
        "/api/v1/bookings/holds",
        headers={"Idempotency-Key": "idemp-p4a-1"},
        json={"listing_id": listing["id"], "cargo_requirement_id": cargo["id"]},
    )
    assert h1.status_code == 201
    booking = h1.json()
    assert booking["status"] == "RESERVED"

    h_retry = await client.post(
        "/api/v1/bookings/holds",
        headers={"Idempotency-Key": "idemp-p4a-1"},
        json={"listing_id": listing["id"], "cargo_requirement_id": cargo["id"]},
    )
    assert h_retry.status_code == 201
    assert h_retry.json()["id"] == booking["id"]

    # 2. Create payment order -> PAYMENT_PENDING
    order_res = await client.post(
        "/api/v1/payments/orders",
        json={"booking_id": booking["id"]},
    )
    assert order_res.status_code == 201
    order = order_res.json()
    assert order["status"] == "CREATED"

    # 3. Invalid HMAC signature -> 401
    wh_payload = {
        "event_id": "evt_p4a_1",
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_p4a_1",
                    "order_id": order["gateway_order_id"],
                    "amount": order["amount_paise"],
                }
            }
        },
    }
    raw = json.dumps(wh_payload).encode("utf-8")
    bad_wh = await client.post(
        "/api/v1/payments/webhooks/razorpay",
        content=raw,
        headers={"X-Razorpay-Signature": "bad-sig"},
    )
    assert bad_wh.status_code == 401

    # 4. Valid signed webhook confirms booking & writes 3-line ledger
    ok_wh = await client.post(
        "/api/v1/payments/webhooks/razorpay",
        content=raw,
        headers={"X-Razorpay-Signature": _sign(raw)},
    )
    assert ok_wh.status_code == 200
    assert ok_wh.json()["status"] == "confirmed"
    assert ok_wh.json()["booking_status"] == "CONFIRMED"

    # 5. Duplicate webhook ignored cleanly
    dup_wh = await client.post(
        "/api/v1/payments/webhooks/razorpay",
        content=raw,
        headers={"X-Razorpay-Signature": _sign(raw)},
    )
    assert dup_wh.status_code == 200
    assert dup_wh.json()["status"] == "duplicate_ignored"

    ledger_res = await client.get(f"/api/v1/payments/bookings/{booking['id']}/ledger")
    assert ledger_res.status_code == 200
    entries = ledger_res.json()
    assert [e["entry_type"] for e in entries] == [
        "ESCROW_CREDIT",
        "PLATFORM_FEE",
        "PROVIDER_PAYABLE",
    ]


async def test_hold_sweeper_and_late_webhook_auto_refund(api_client, db_session):
    client, app = api_client
    listing = await _publish_indore_mumbai_listing(
        client, app, db_session, "p4b", offline_len_mm=0, price_per_kg_paise=800
    )

    # Trader 1 acquires hold and payment order
    await _sync_trader(client, app, "fb-trader-1", "Trader One")
    c1 = await _create_cargo(client)
    b1 = (
        await client.post(
            "/api/v1/bookings/holds",
            headers={"Idempotency-Key": "idemp-t1"},
            json={"listing_id": listing["id"], "cargo_requirement_id": c1["id"]},
        )
    ).json()
    o1 = (
        await client.post("/api/v1/payments/orders", json={"booking_id": b1["id"]})
    ).json()

    # Force hold expiration in DB & run sweeper
    alloc = await db_session.scalar(
        select(CapacityAllocation).where(CapacityAllocation.booking_id == uuid.UUID(b1["id"]))
    )
    assert alloc is not None
    alloc.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    await db_session.commit()

    swept = await sweep_expired_holds(db_session)
    assert swept == 1

    # Verify capacity freed
    db_listing = await db_session.get(CapacityListing, uuid.UUID(listing["id"]))
    assert db_listing is not None
    assert db_listing.allocated_weight_grams == 0
    assert db_listing.allocated_floor_area_mm2 == 0

    # Trader 2 now books the truck space
    await _sync_trader(client, app, "fb-trader-2", "Trader Two")
    c2 = await _create_cargo(client)
    b2_res = await client.post(
        "/api/v1/bookings/holds",
        headers={"Idempotency-Key": "idemp-t2"},
        json={"listing_id": listing["id"], "cargo_requirement_id": c2["id"]},
    )
    assert b2_res.status_code == 201

    # Trader 1's delayed payment.captured webhook arrives -> auto-refund triggered!
    late_wh = {
        "event_id": "evt_late_t1",
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_late_t1",
                    "order_id": o1["gateway_order_id"],
                    "amount": o1["amount_paise"],
                }
            }
        },
    }
    raw = json.dumps(late_wh).encode("utf-8")
    wh_res = await client.post(
        "/api/v1/payments/webhooks/razorpay",
        content=raw,
        headers={"X-Razorpay-Signature": _sign(raw)},
    )
    assert wh_res.status_code == 200
    assert wh_res.json()["status"] == "auto_refunded"
    assert wh_res.json()["booking_status"] == "EXPIRED_REFUND_PENDING"
    assert len(app.state.fake_gateway.refund_calls) == 1
    assert app.state.fake_gateway.refund_calls[0]["payment_id"] == "pay_late_t1"

    override_firebase_user(app, FirebaseClaims(uid="fb-trader-1"))
    ledger = (await client.get(f"/api/v1/payments/bookings/{b1['id']}/ledger")).json()
    assert [e["entry_type"] for e in ledger] == ["REFUND_DEBIT"]


async def test_cancel_hold_frees_capacity(api_client, db_session):
    client, app = api_client
    listing = await _publish_indore_mumbai_listing(client, app, db_session, "p4c", offline_len_mm=0)
    await _sync_trader(client, app, "fb-trader-c", "Cancel Trader")
    cargo = await _create_cargo(client)

    b = (
        await client.post(
            "/api/v1/bookings/holds",
            headers={"Idempotency-Key": "idemp-cancel"},
            json={"listing_id": listing["id"], "cargo_requirement_id": cargo["id"]},
        )
    ).json()

    cancel_res = await client.post(f"/api/v1/bookings/{b['id']}/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"

    # Space is free again for another booking
    b_again = await client.post(
        "/api/v1/bookings/holds",
        headers={"Idempotency-Key": "idemp-after-cancel"},
        json={"listing_id": listing["id"], "cargo_requirement_id": cargo["id"]},
    )
    assert b_again.status_code == 201


async def test_gateway_placeholder_keys_use_instant_sandbox_fallback():
    from app.integrations.payments.cashfree import CashfreeGateway
    from app.integrations.payments.razorpay import RazorpayGateway

    rzp = RazorpayGateway(
        key_id="rzp_test_placeholder",
        key_secret="rzp_test_secret",
        webhook_secret="rzp_webhook_secret",
        sandbox_fallback=True,
    )
    rzp_order = await rzp.create_order(
        amount_paise=150_000,
        receipt="CS-2701-TEST",
        expire_by_epoch=1800000000,
    )
    assert rzp_order.gateway_order_id.startswith("order_sandbox_")
    rzp_refund = await rzp.create_refund("pay_1", 150_000, "idemp-r1")
    assert rzp_refund.status == "PROCESSED"

    cf = CashfreeGateway(
        app_id="cf_test_app",
        secret_key="cf_test_secret",
        webhook_secret="cf_webhook_secret",
        sandbox_fallback=True,
    )
    cf_order = await cf.create_order(
        amount_paise=150_000,
        receipt="CS-2701-TEST",
        expire_by_epoch=1800000000,
    )
    assert cf_order.gateway_order_id.startswith("cf_sandbox_")
    cf_refund = await cf.create_refund("pay_2", 150_000, "idemp-c1")
    assert cf_refund.status == "PROCESSED"
