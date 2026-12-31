# CargoShare — Phased Implementation Plan (`phase.md`)

This execution roadmap breaks down the build of **CargoShare** (Pan-India Road Freight Marketplace, Mobile-First React PWA + Python FastAPI Modular Monolith) into **7 vertical-slice phases (Phase 0 – Phase 6)**. Every phase delivers working backend APIs, mobile UI, and automated verification rather than building layers in isolation.

Reference documents: [prd.md](./prd.md) | [architecture.md](./architecture.md) | [frontend.md](./frontend.md)

---

## Summary Timeline (16 Weeks)

| Phase | Focus | Duration | Key Milestone |
| :--- | :--- | :--- | :--- |
| **Phase 0** | Infra, FastAPI Skeleton & Firebase Auth | Week 1 | Mobile Phone OTP login verified by FastAPI + Postgres user sync |
| **Phase 1** | Provider KYC, Fleet Assets & Admin Tier 1 | Weeks 2–3 | Provider uploads docs to MinIO, Admin approves, Truck dims saved |
| **Phase 2** | Pan-India Journeys, Maps & Capacity + Offline Space | Weeks 4–5 | PostGIS `LineString` route + Capacity Listing with locked offline zone |
| **Phase 3** | Cargo Builder, 2D Floor Packing & Matching Search | Weeks 6–7 | Two-stage corridor search + Portrait `<TruckFloorMap />` SVG |
| **Phase 4** | Concurrency-Safe Holds, Payments & ARQ Sweeper | Weeks 8–9 | 50-thread concurrency test passes (0 overbooking) + Sandbox payment |
| **Phase 5** | Digital LR/QR, Driver Ops, POD OTP & Chat | Weeks 10–11 | End-to-end shipment: Pickup weight/photo $\rightarrow$ Transit $\rightarrow$ OTP POD |
| **Phase 6** | Production Adapters, Security Audit & Launch | Weeks 12–16 | Mappls/Google, Cashfree VRS, Route payouts, GSP E-Way Bill, Cloud deploy |

---

## Phase 0: Foundation, Docker Infra & Firebase Auth (Week 1)

**Goal:** Local infrastructure running, FastAPI modular monolith scaffolded, and mobile-first PWA authenticating via Firebase.

### Deliverables
- **Infrastructure (`docker-compose.yml`):**
  - `db` (`postgis/postgis:16-3.4`)
  - `redis` (`redis:7-alpine`)
  - `minio` (`minio/minio` for local S3)
  - `api` (FastAPI + `uvicorn`) & `worker` (`arq`)
- **Backend Core (`app/core/` & `app/modules/identity/`):**
  - Pydantic `BaseSettings` config + structured error handlers (`correlation_id`).
  - Async SQLAlchemy 2.0 engine + `async_sessionmaker(expire_on_commit=False)` + Alembic setup.
  - Firebase Admin SDK verification (`verify_id_token(token, check_revoked=True)`) in `app/core/security.py`.
  - `users` table (`id` UUID, `firebase_uid` unique, `role`, `phone`, `email`, `is_active`).
  - Endpoints: `POST /api/v1/auth/sync`, `GET /api/v1/users/me`, `GET /healthz`.
- **Mobile-First PWA Frontend (`frontend/`):**
  - React + TypeScript + Vite + Tailwind CSS + `shadcn/ui` + `vaul` (bottom sheets) + `vite-plugin-pwa`.
  - `MobileShell` (`360px–430px` viewport, sticky 4-tab bottom nav per role, `>= 44px` touch targets) + adaptive `AdminShell`.
  - Firebase JS SDK sign-in (`+91` Phone OTP, Google, Email), `openapi-typescript` + `openapi-fetch` client (auto-injecting Firebase ID token + `401` refresh retry), and `shared/lib/units.ts` (`Vitest` unit-tested).

### Exit Criteria
- [ ] `docker compose up` starts PostGIS, Redis, MinIO, FastAPI, and ARQ cleanly.
- [ ] User signs in on mobile viewport (`390×844`), FastAPI verifies Firebase ID token, and syncs a `users` row in PostgreSQL.
- [ ] `units.ts` `Vitest` suite and `openapi-typescript` type check pass.

---

## Phase 1: Provider Onboarding, Fleet Assets & Admin Verification (Weeks 2–3)

**Goal:** Logistics providers can apply, submit compliance docs via pre-signed S3 URLs, get approved by Admin, and register trucks.

### Deliverables
- **Adapters:**
  - `app/integrations/storage/s3.py` (MinIO/R2/S3 pre-signed upload & short-lived download URLs).
  - `app/integrations/kyc/manual.py` (`KYCVerifier` Tier 1 manual review flow).
- **Backend Modules (`providers/`, `fleet/`, `admin_trust/`):**
  - Tables: `provider_profiles`, `provider_documents`, `verification_history` (append-only), `transport_assets`.
  - Endpoints:
    - `POST /api/v1/providers/apply`, `POST /api/v1/providers/documents/presign`, `GET /api/v1/providers/me`
    - `POST /api/v1/assets`, `GET /api/v1/assets`, `PATCH /api/v1/assets/{id}` (internal `mm`, door `mm`, `clearance_mm`, `max_payload_grams`, RC/National & State Permit/Fitness/Insurance expiry dates)
    - `GET /api/v1/admin/providers/pending`, `POST /api/v1/admin/providers/{id}/decision`
- **Mobile UI:**
  - Provider KYC onboarding wizard using `<PhotoCapture />` (`<input capture="environment">` + `browser-image-compression` to `<350 KB` before MinIO pre-signed `PUT`).
  - Add/Edit Truck form with dimension helper (`cm`/`ft` $\rightarrow$ `mm`) & document expiry fields.
  - Admin verification queue (mobile cards + bottom-sheet document viewer on mobile; `AdminShell` sidebar on desktop).

### Exit Criteria
- [ ] Provider uploads KYC & RC docs directly to MinIO via pre-signed URLs (never exposed publicly).
- [ ] Admin approves Tier 1 provider; `verification_history` records immutable audit trail.
- [ ] IDOR tests confirm a provider cannot edit or view another provider's assets or docs.

---

## Phase 2: Pan-India Journeys, Maps & Capacity Publishing (Weeks 4–5)

**Goal:** Approved providers publish Pan-India highway journeys and cargo space (including already-loaded offline cargo).

### Deliverables
- **Adapters & Caching:**
  - `app/integrations/maps/osrm_osm.py` (Nominatim/Photon geocoding + OSRM highway `LineString` route polyline).
  - PostgreSQL `geocode_cache` table.
- **Backend Modules (`journeys/`, `capacity/`):**
  - Tables: `journeys` (`GEOGRAPHY(LineString, 4326)` + GIST index), `capacity_listings` (`BIGINT` constraints), `capacity_allocations` (`OFFLINE_OCCUPANCY | HOLD | CONFIRMED`), `capacity_floor_rects` (`is_locked`).
  - Endpoints:
    - `POST /api/v1/journeys`, `GET /api/v1/journeys`
    - `POST /api/v1/capacity-listings`, `GET /api/v1/capacity-listings/{id}`, `GET /api/v1/capacity-listings/{id}/layout`
- **Mobile UI:**
  - Provider "Publish Journey & Capacity" flow with `MapLibre GL` route preview, pricing (`price_per_kg`, chargeable weight factor), and a visual **Offline Space Slider** (`0 ft – 32 ft`) updating `<TruckFloorMap />` in real time.

### Exit Criteria
- [ ] Provider creates an interstate Pan-India journey; PostGIS stores valid `LineString` geometry.
- [ ] `OFFLINE_OCCUPANCY` creates a locked `capacity_floor_rects` block at `x = 0` (`is_locked = True`).
- [ ] DB `CHECK` constraints reject any listing update exceeding usable weight or floor area.

---

## Phase 3: Cargo Builder, 2D Floor Bin-Packing & Matching Search (Weeks 6–7)

**Goal:** Traders specify cargo packages and search Pan-India routes with deterministic 2D physical feasibility verification and live SVG truck layout previews.

### Deliverables
- **2D Packing Engine (`app/modules/capacity/packing/floor_2d.py`):**
  - Physical door & internal height check.
  - Stack-to-column reduction (`is_stackable` vs. non-stackable full-column allocation).
  - `rectpack` (`GuillotineBssfSas`) packing with `clearance_mm`, `can_rotate` handling, and heavy-to-front (`x = 0`) sorting.
  - Incremental placement around existing rects + pre-dispatch re-pack fallback around `is_locked = True` zones.
- **Backend Modules (`cargo/`, `matching/`):**
  - Tables: `cargo_requirements`, `cargo_packages`.
  - Endpoints: `POST /api/v1/cargo-requirements`, `GET /api/v1/cargo-requirements`, `POST /api/v1/matching/search`.
  - Two-stage matching:
    1. **Stage 1 (SQL/PostGIS):** `ST_DWithin` + `ST_LineLocatePoint(pickup) < ST_LineLocatePoint(drop)` + commodity compatibility matrix + lower-bound weight/area.
    2. **Stage 2 (Python):** Run `floor_2d.py` on top ~30 candidates, compute chargeable weight price, and rank.
- **Mobile UI:**
  - 3-Step Trader Cargo Calculator (`React Hook Form` + `Zod`, `cm`/`ft` & `kg` inputs converted via `units.ts`).
  - Stacked Search Result cards + `vaul` Bottom-sheet filters.
  - **Portrait `<TruckFloorMap />` SVG** (cab at top `x=0`, tailgate at bottom; locked gray offline, blue confirmed, emerald candidate blocks; tap-to-inspect bottom sheet) + `Vitest` coordinate scaling tests.

### Exit Criteria
- [ ] `pytest` unit suite verifies non-stackable dead-space prevention, rotation locks, clearance subtraction, and locked offline zones.
- [ ] Corridor search matches intermediate highway pickups/drops (`pickup < drop`) in `< 300 ms` p95.
- [ ] Mobile browser displays accurate portrait SVG truck floor layout preview.

---

## Phase 4: Concurrency-Safe Holds, Payments & ARQ Worker (Weeks 8–9)

**Goal:** Zero overbooking under concurrent load, Razorpay/Cashfree sandbox checkout, automated hold expiry, and late-webhook refund protection.

### Deliverables
- **Backend Modules (`bookings/`, `payments/`) & Worker (`workers/hold_sweeper.py`):**
  - Tables: `bookings`, `booking_status_history`, `payment_orders`, `webhook_events`, `payment_ledger` (append-only), `refunds`.
  - `POST /api/v1/bookings/holds`: `Idempotency-Key`, `SELECT ... FOR UPDATE` on `capacity_listings`, 2D packing check, 10-min `RESERVED` hold + floor rects saved and committed *before* payment gateway HTTP calls.
  - `integrations/payments/razorpay.py` (and `cashfree.py` interface): `POST /payments/orders` (`expire_by` = `hold_expires_at`), `POST /payments/webhooks/{provider}` (HMAC signature verification, `webhook_events` deduplication, late-webhook re-pack check $\rightarrow$ confirm or auto-refund).
  - `arq` cron job (`hold_sweeper.py`, every 30s): expires timed-out `HOLD` allocations, frees `capacity_floor_rects`, decrements counters, marks bookings `EXPIRED`.
- **Mobile UI:**
  - `vaul` Bottom-sheet Checkout with server-synced `<HoldCountdown />` (10-min UTC timer) + mobile Razorpay/Cashfree checkout (native UPI intent).
  - "My Bookings" status cards & payment receipt view.

### Exit Criteria
- [ ] `pytest-asyncio` **50-concurrent-request stress test** (`tests/concurrency/`) passes: exact 1 booking succeeds, 49 fail cleanly with `409 Conflict`, 0 overbookings.
- [ ] Simulated delayed `payment.captured` webhook after hold expiry triggers automatic refund and ledger entry if space was taken.
- [ ] Abandoned hold auto-releases within 30 seconds via ARQ sweeper.

---

## Phase 5: Digital LR, Driver Ops, Transactional POD OTP & Chat (Weeks 10–11)

**Goal:** Full operational execution from QR pickup verification to OTP Proof-of-Delivery, booking chat, and dispute resolution.

### Deliverables
- **Compliance & Notifications (`integrations/compliance/lr_pdf.py`, `integrations/notifications/`):**
  - ARQ job generates Digital Lorry Receipt (LR) PDF + QR code on `CONFIRMED` and uploads to S3.
  - `WhatsAppEmailSender` / `DevConsole` for booking alerts & **transactional POD OTP** (separate from Firebase login auth).
- **Backend Modules (`tracking/`, `communications/`, `admin_trust/`):**
  - Tables: `pickup_verifications`, `shipment_milestones`, `delivery_proofs`, `messages`, `reviews`, `disputes`, `settlement_records`.
  - Driver Endpoints (isolated from financial data): `GET /api/v1/driver/journeys/{id}/manifest`, `POST /api/v1/driver/bookings/{id}/pickup-verify` (actual scale weight, $\pm 5\%$ tolerance check, pre-loading photos $\rightarrow$ `LOADED`).
  - Tracking & POD: `POST /api/v1/shipments/{id}/milestones`, `POST /api/v1/shipments/{id}/pod/send-otp`, `POST /api/v1/shipments/{id}/pod/verify` (OTP + photo $\rightarrow$ `DELIVERED` + $T+1$ escrow settlement entry), `GET /api/v1/shipments/{id}/tracking`.
  - Chat & Trust: `GET/POST /api/v1/bookings/{id}/messages`, `GET /api/v1/bookings/{id}/messages/stream` (SSE), `POST /api/v1/bookings/{id}/reviews`, `POST /api/v1/bookings/{id}/disputes`, `POST /api/v1/admin/disputes/{id}/resolve`.
- **Mobile UI:**
  - High-contrast `/driver` field UI (3 bottom tabs: `Manifest`, `Scan QR`, `Deliver`): `QrScannerSheet` (`html5-qrcode`), scale-weight & compressed `<PhotoCapture />`, milestone buttons, recipient OTP POD verification, and IndexedDB offline manifest caching (`persistQueryClient`).
  - Trader/Provider live tracking timeline, LR PDF/QR download, `<ChatThread />` SSE view, and review/dispute forms.

### Exit Criteria
- [ ] Complete Pan-India consignment lifecycle passes in integration tests and on mobile viewport (`Search -> Hold -> Pay -> LR/QR -> Driver Pickup -> Transit -> OTP POD -> Review`).
- [ ] Driver JWT/endpoints return zero provider revenue or payout fields.

---

## Phase 6: Production Adapter Upgrades, QA & Deployment (Weeks 12–16)

**Goal:** Enable Phase 1.5/2 automated Indian logistics APIs via environment switches, run full security & mobile QA, and deploy to production.

### Deliverables
- **Phase 1.5 / 2 Adapter Integrations (`.env` toggled):**
  - **Maps:** `MapplsProvider` or `GoogleMapsProvider` (live traffic ETAs + transport nagar geocoding).
  - **KYC:** `CashfreeVRS` / `SandboxCoIn` automated PAN, GSTIN, Vehicle RC, and Bank penny-drop (`Tier 2` verification).
  - **Settlements:** `RazorpayRoute` / `CashfreeEasySplit` automated $T+1$ escrow payouts via ARQ worker.
  - **Notifications & Compliance:** `Msg91DltSmsSender` (TRAI DLT SMS fallback for POD OTP), `GspEwayBillProvider` (pre-dispatch E-Way Bill validation for consignments > ₹50,000), `InsuranceProvider` quote/policy integration.
  - **Localization:** Multi-language UI support (English, Hindi & major Indian regional languages).
- **Testing & Hardening:**
  - Playwright mobile E2E suite (`390×844` viewport across Trader, Provider, Driver—including offline manifest cache—and Admin flows).
  - CI OpenAPI contract gate (`openapi-typescript` + `tsc --noEmit`), IDOR, S3 pre-signed URL expiry, HMAC webhook, and rate-limiting security audit.
  - 4G payload & bundle optimization (Brotli/Gzip, PWA asset precaching, lazy-loaded route chunks).
- **Production Deployment:**
  - HTTPS reverse proxy, stateless FastAPI + ARQ worker containers, managed PostgreSQL/PostGIS with PITR backups, managed Redis, Cloudflare R2 / AWS S3, structured JSON logging & health checks.

### Exit Criteria
- [ ] All unit, integration, concurrency (`0` overbookings), and Playwright mobile E2E tests pass in CI.
- [ ] Live production/staging environment passes end-to-end verification with clearly labeled test consignments.
