import json
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import settings
from app.core.logging import JsonLogFormatter
from app.core.security import FirebaseClaims
from app.integrations.compliance.eway_insurance import (
    DeclaredValueInsuranceProvider,
    DigitInsuranceAdapter,
    GspEwayBillProvider,
    StubEwayBillProvider,
)
from app.integrations.factory import get_kyc_verifier, get_maps_provider, get_payout_gateway
from app.integrations.maps.google_mappls import _decode_polyline
from app.integrations.payments.settlements import (
    CashfreeEasySplitAdapter,
    RazorpayRouteAdapter,
)
from app.modules.identity.models import User
from app.modules.payments.models import (
    LedgerEntryType,
    PaymentLedger,
    SettlementRecord,
    SettlementStatus,
)
from tests.conftest import override_firebase_user
from tests.test_phase3_cargo_matching import _publish_indore_mumbai_listing, _sync_trader
from tests.test_phase4_bookings_payments import _create_cargo


async def test_phase6_adapters_eway_insurance_and_t1_settlements(api_client, db_session):
    client, app = api_client

    # 1. Verify default & Phase 6 adapter contracts
    assert settings.S3_PRESIGN_EXPIRY_SECONDS <= 300
    assert len(_decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")) >= 2

    eway_stub = StubEwayBillProvider()
    under_50k = await eway_stub.validate_eway_bill(
        declared_value_paise=4_000_000,
        eway_bill_number=None,
        origin_name="Nashik",
        destination_name="Mumbai",
    )
    assert under_50k.required is False and under_50k.valid is True

    over_50k_bad = await eway_stub.validate_eway_bill(
        declared_value_paise=6_000_000,
        eway_bill_number="123",
        origin_name="Nashik",
        destination_name="Mumbai",
    )
    assert over_50k_bad.required is True and over_50k_bad.valid is False

    over_50k_ok = await GspEwayBillProvider("https://gsp.local", "", "").validate_eway_bill(
        declared_value_paise=6_000_000,
        eway_bill_number="123456789012",
        origin_name="Nashik",
        destination_name="Mumbai",
    )
    assert over_50k_ok.required is True and over_50k_ok.valid is True

    q1 = await DeclaredValueInsuranceProvider().quote_coverage(
        booking_code="CS-1", declared_value_paise=10_000_000, cargo_category="GENERAL"
    )
    q2 = await DigitInsuranceAdapter("https://digit.local", "key").quote_coverage(
        booking_code="CS-1", declared_value_paise=10_000_000, cargo_category="FRAGILE"
    )
    assert q1.premium_paise == 25_000
    assert q2.premium_paise == 40_000 and q2.policy_reference.startswith("DIG-")

    rzp_out = await RazorpayRouteAdapter("k", "s").release_payout(
        settlement_id="s1", provider_id="p1", amount_paise=100_000, booking_code="CS-1"
    )
    cf_out = await CashfreeEasySplitAdapter("a", "s").release_payout(
        settlement_id="s1", provider_id="p1", amount_paise=100_000, booking_code="CS-1"
    )
    assert rzp_out.transfer_reference.startswith("trf_rzp_")
    assert cf_out.transfer_reference.startswith("trf_cf_")

    # 2. Verify /readyz endpoint reports DB + active adapters
    ready = await client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json()["db"] == "ok"
    assert ready.json()["adapters"]["maps"] == settings.MAPS_PROVIDER

    # 3. Verify booking compliance endpoints (E-Way Bill + Insurance quote) & T+1 Settlement batch
    listing = await _publish_indore_mumbai_listing(client, app, db_session, "p6")
    await _sync_trader(client, app, "fb-trader-p6", "Trader P6")
    cargo = await _create_cargo(client)
    hold = await client.post(
        "/api/v1/bookings/holds",
        headers={"Idempotency-Key": "idemp-p6-1"},
        json={"listing_id": listing["id"], "cargo_requirement_id": cargo["id"]},
    )
    booking = hold.json()

    ewb_res = await client.post(
        f"/api/v1/bookings/{booking['id']}/eway-bill/validate",
        json={"declared_value_paise": 7_500_000, "eway_bill_number": "181000120456"},
    )
    assert ewb_res.status_code == 200
    assert ewb_res.json()["required"] is True and ewb_res.json()["valid"] is True

    ins_res = await client.post(
        f"/api/v1/bookings/{booking['id']}/insurance-quote",
        json={"declared_value_paise": 7_500_000},
    )
    assert ins_res.status_code == 200
    assert ins_res.json()["coverage_paise"] == 7_500_000

    # Seed a due SCHEDULED SettlementRecord (scheduled 1h ago) -> Admin processes batch
    db_session.add(
        SettlementRecord(
            booking_id=uuid.UUID(booking["id"]),
            provider_id=uuid.UUID(booking["provider_id"]),
            gross_amount_paise=booking["total_amount_paise"],
            platform_fee_paise=5000,
            net_payout_paise=booking["total_amount_paise"] - 5000,
            status=SettlementStatus.SCHEDULED.value,
            scheduled_for=datetime.now(UTC) - timedelta(hours=1),
        )
    )
    admin = User(firebase_uid="fb-admin-p6", role="ADMIN", full_name="Phase 6 Admin")
    db_session.add(admin)
    await db_session.commit()

    override_firebase_user(app, FirebaseClaims(uid="fb-admin-p6"))
    proc = await client.post("/api/v1/admin/settlements/process-due")
    assert proc.status_code == 200
    released = proc.json()
    assert len(released) == 1
    assert released[0]["status"] == "RELEASED"
    assert released[0]["payout_reference"].startswith("trf_")

    ledger_rows = (
        await db_session.scalars(
            select(PaymentLedger).where(
                PaymentLedger.booking_id == uuid.UUID(booking["id"]),
                PaymentLedger.entry_type == LedgerEntryType.SETTLEMENT_RELEASE.value,
            )
        )
    ).all()
    assert len(ledger_rows) == 1


async def test_phase6_rate_limiter_and_json_logging(api_client):
    client, app = api_client

    # Structured JSON log formatting check
    record = logging.LogRecord(
        name="cargoshare.http",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="http_request",
        args=(),
        exc_info=None,
    )
    record.correlation_id = "corr-123"
    record.method = "GET"
    record.path = "/healthz"
    record.status_code = 200
    record.duration_ms = 1.25
    parsed_log = json.loads(JsonLogFormatter().format(record))
    assert parsed_log["correlation_id"] == "corr-123"
    assert parsed_log["status_code"] == 200

    # Rate limit enforcement
    app.state.rate_limiter.max_requests = 2
    app.state.rate_limiter.reset()
    r1 = await client.get("/api/v1/catalog/presets?q=Tata")
    r2 = await client.get("/api/v1/catalog/presets?q=Tata")
    r3 = await client.get("/api/v1/catalog/presets?q=Tata")
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers

    # Restore generous limit & confirm adapters instantiate cleanly
    app.state.rate_limiter.max_requests = 180
    app.state.rate_limiter.reset()
    assert get_maps_provider() is not None
    assert get_kyc_verifier() is not None
    assert get_payout_gateway() is not None


async def test_sandbox_payment_confirm_endpoint(api_client, db_session):
    client, app = api_client
    listing = await _publish_indore_mumbai_listing(client, app, db_session, "p6sbx")
    await _sync_trader(client, app, "fb-trader-p6sbx", "Trader Sandbox")
    cargo = await _create_cargo(client)

    hold = await client.post(
        "/api/v1/bookings/holds",
        headers={"Idempotency-Key": "idemp-p6-sbx"},
        json={"listing_id": listing["id"], "cargo_requirement_id": cargo["id"]},
    )
    booking = hold.json()

    order_res = await client.post("/api/v1/payments/orders", json={"booking_id": booking["id"]})
    assert order_res.status_code == 201

    sbx = await client.post(
        "/api/v1/payments/sandbox/confirm",
        json={"booking_id": booking["id"]},
    )
    assert sbx.status_code == 200
    assert sbx.json()["booking_status"] == "CONFIRMED"


async def test_local_disk_object_storage_signed_upload_and_download(api_client, tmp_path):
    from app.integrations.factory import get_object_storage
    from app.integrations.storage.local import LocalDiskObjectStorage

    client, app = api_client
    local_store = LocalDiskObjectStorage(
        root_dir=str(tmp_path),
        api_base_url="http://testserver",
        signing_secret="local-test-secret",
    )
    app.dependency_overrides[get_object_storage] = lambda: local_store

    upload = await local_store.create_presigned_upload(
        "providers/p1/pan/doc.pdf", "application/pdf", expires_seconds=120
    )
    put_res = await client.put(
        upload.upload_url.replace("http://testserver", ""),
        content=b"%PDF-1.4 test pan",
        headers={"Content-Type": "application/pdf"},
    )
    assert put_res.status_code == 200

    # Tampered signature rejected with 403
    bad_get = await client.get(
        "/api/v1/storage/local/providers/p1/pan/doc.pdf?op=get&exp=9999999999&sig=bad"
    )
    assert bad_get.status_code == 403

    dl_url = await local_store.create_presigned_download(
        "providers/p1/pan/doc.pdf", expires_seconds=120
    )
    get_res = await client.get(dl_url.replace("http://testserver", ""))
    assert get_res.status_code == 200
    assert get_res.content == b"%PDF-1.4 test pan"
