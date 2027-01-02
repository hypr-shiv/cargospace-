from app.core.security import FirebaseClaims
from tests.conftest import override_firebase_user


async def test_healthz(api_client):
    client, _ = api_client
    res = await client.get("/healthz")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "X-Correlation-ID" in res.headers


async def test_auth_sync_and_me_flow(api_client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ALLOW_DEV_ADMIN_LOGIN", False)
    client, app = api_client
    override_firebase_user(
        app,
        FirebaseClaims(
            uid="fb-uid-trader-1",
            phone_number="+919876543210",
            email="trader@example.in",
            name="Aarav Traders",
        ),
    )

    sync_res = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "TRADER", "full_name": "Aarav Logistics"},
    )
    assert sync_res.status_code == 200
    body = sync_res.json()
    assert body["is_new_user"] is True
    assert body["user"]["firebase_uid"] == "fb-uid-trader-1"
    assert body["user"]["role"] == "TRADER"
    assert body["user"]["phone"] == "+919876543210"

    # Second sync without switch_role is idempotent and does not change role
    sync_again = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "PROVIDER"},
    )
    assert sync_again.status_code == 200
    assert sync_again.json()["is_new_user"] is False
    assert sync_again.json()["user"]["role"] == "TRADER"

    # Explicit switch_role updates between self-registerable roles
    switch_driver = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "DRIVER", "switch_role": True},
    )
    assert switch_driver.status_code == 200
    assert switch_driver.json()["is_new_user"] is False
    assert switch_driver.json()["user"]["role"] == "DRIVER"

    # Switching into ADMIN is still forbidden
    switch_admin = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "ADMIN", "switch_role": True},
    )
    assert switch_admin.status_code == 403

    me_res = await client.get("/api/v1/users/me")
    assert me_res.status_code == 200
    assert me_res.json()["id"] == body["user"]["id"]
    assert me_res.json()["role"] == "DRIVER"


async def test_cannot_self_register_as_admin(api_client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ALLOW_DEV_ADMIN_LOGIN", False)
    client, app = api_client
    override_firebase_user(
        app,
        FirebaseClaims(uid="fb-uid-attacker", email="attacker@example.in"),
    )

    res = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "ADMIN"},
    )
    assert res.status_code == 403
    assert res.json()["error"]["message"] == "Cannot self-register with ADMIN role"


async def test_dev_admin_toggle_and_unlocked_role_switching(api_client, monkeypatch):
    from app.core.config import settings

    client, app = api_client
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "ALLOW_DEV_ADMIN_LOGIN", True)

    override_firebase_user(
        app,
        FirebaseClaims(uid="fb-uid-multi", email="any.user@gmail.com", name="Any User"),
    )

    r1 = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "ADMIN", "switch_role": True},
    )
    assert r1.status_code == 200
    assert r1.json()["user"]["role"] == "ADMIN"

    r2 = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "TRADER", "switch_role": True},
    )
    assert r2.status_code == 200
    assert r2.json()["user"]["role"] == "TRADER"

    r3 = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "PROVIDER", "switch_role": True},
    )
    assert r3.status_code == 200
    assert r3.json()["user"]["role"] == "PROVIDER"

    r4 = await client.post(
        "/api/v1/auth/sync",
        json={"requested_role": "DRIVER", "switch_role": True},
    )
    assert r4.status_code == 200
    assert r4.json()["user"]["role"] == "DRIVER"


async def test_missing_token_returns_401(api_client):
    client, _ = api_client
    res = await client.get("/api/v1/users/me")
    assert res.status_code == 401


def test_render_database_url_and_csv_cors_normalization():
    from app.core.config import Settings

    cfg = Settings(
        DATABASE_URL="postgres://user:pass@dpg-123.singapore-postgres.render.com/cargoshare",
        CORS_ORIGINS="https://cargoshare-web.onrender.com, https://cargoshare.in",
        ADMIN_EMAILS="admin1@cargoshare.in,admin2@cargoshare.in",
    )
    assert cfg.DATABASE_URL.startswith("postgresql+asyncpg://user:pass@")
    assert cfg.CORS_ORIGINS == [
        "https://cargoshare-web.onrender.com",
        "https://cargoshare.in",
    ]
    assert cfg.ADMIN_EMAILS == ["admin1@cargoshare.in", "admin2@cargoshare.in"]
