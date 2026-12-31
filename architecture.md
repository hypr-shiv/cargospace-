# CargoShare — System & Technical Architecture (`architecture.md`)

This document defines the technical architecture, database design, concurrency controls, 2D packing engine, external integration layer, and mobile-first frontend architecture for **CargoShare** (Pan-India Road Freight Marketplace). For product requirements and scope, see [prd.md](./prd.md).

---

## 1. High-Level System Architecture

CargoShare uses a **Modular Monolith** backend in Python **FastAPI** paired with **PostgreSQL + PostGIS** as the single transactional source of truth, **Redis + ARQ** for async background jobs and caching, **S3-compatible object storage** for private documents/photos, and a **mobile-first React PWA** frontend.

```mermaid
flowchart TD
    subgraph Client["Mobile-First Clients (React SPA / PWA)"]
        T["Trader Mobile Web (/trader)"]
        P["Provider Mobile Web (/provider)"]
        D["Driver Field App (/driver)"]
        A["Admin Portal (/admin)"]
    end

    Proxy["Reverse Proxy / HTTPS / Rate Limiter"]

    subgraph Backend["FastAPI Modular Monolith (/api/v1)"]
        API["REST API + SSE Endpoints"]
        Auth["Identity & RBAC / IDOR Guards"]
        Match["2-Stage Matching Engine"]
        Pack["2D Floor Bin-Packing Engine"]
        Book["Booking & Hold Engine"]
        Pay["Payments & Escrow Ledger"]
        Ops["Driver Ops, LR/QR & POD"]
        Int["Swappable Integration Adapters"]
    end

    subgraph Data["Data & Async Infrastructure"]
        PG["PostgreSQL 16 + PostGIS (Primary Source of Truth)"]
        RD["Redis (ARQ Queue, Cache, SSE Pub/Sub)"]
        WK["ARQ Async Worker (Hold Sweeper, Webhooks, PDFs, Alerts)"]
        S3["S3 / MinIO / R2 (Private KYC, LR PDFs, POD Photos)"]
    end

    subgraph External["External APIs (Phase 1 -> Phase 2)"]
        FB["Firebase Auth (Phone OTP, Google, Email)"]
        PGW["Razorpay / Cashfree (+ Route / Easy Split)"]
        MAP["OSRM / Nominatim -> Mappls / Google Maps"]
        NOTIF["Resend + WhatsApp Cloud -> MSG91 DLT SMS"]
        KYC["Manual Review -> Cashfree VRS / Sandbox.co.in"]
        COMP["LR PDF/QR -> GSP E-Way Bill + Insurance API"]
    end

    T & P & D & A -->|ID Token| Proxy --> API
    T & P & D -.->|Sign-in| FB
    API --> Auth --> Match & Book & Pay & Ops
    Auth -.->|verify_id_token| FB
    Match --> Pack
    Match & Book & Pay & Ops --> PG
    Book & Pay & Ops --> Int
    API --> RD
    RD --> WK --> PG & Int
    Int --> PGW & MAP & NOTIF & KYC & COMP & S3
```

### Why Modular Monolith (Not Microservices)
1. **Atomic Booking + 2D Packing + Ledger:** Reserving physical truck floor space and creating a booking/hold must succeed or fail inside a **single PostgreSQL ACID transaction** (`SELECT ... FOR UPDATE`). Microservices would require complex distributed Sagas with no benefit at initial scale.
2. **Shared Domain Types:** FastAPI, Pydantic v2, SQLAlchemy 2.0 models, and the ARQ async worker share one codebase and one schema contract.
3. **Clean Extraction Path:** Every domain lives in an isolated module under `app/modules/` and communicates through service interfaces, allowing `matching` or `notifications` to be extracted later if scale demands it.

---

## 2. Backend Module Structure & Dependency Rules

```text
cargospace-backend/
├── app/
│   ├── main.py                      # FastAPI lifespan, router mounting, global error handlers
│   ├── core/
│   │   ├── config.py                # Pydantic BaseSettings (.env config & feature/adapter flags)
│   │   ├── database.py              # AsyncEngine, async_sessionmaker(expire_on_commit=False), get_db()
│   │   ├── security.py              # Firebase ID token verification (firebase-admin), RBAC + IDOR Depends()
│   │   ├── redis.py                 # Redis client, rate-limiting, ARQ pool
│   │   └── exceptions.py            # Structured JSON error responses (correlation_id)
│   ├── integrations/                # Adapter pattern: external vendors never leak into domain logic
│   │   ├── base.py                  # Python Protocols (PaymentGateway, MapsProvider, KYCVerifier, etc.)
│   │   ├── factory.py               # Resolves active Phase 1 vs Phase 2 adapter from settings
│   │   ├── payments/                # razorpay.py, cashfree.py
│   │   ├── maps/                    # osrm_osm.py, mappls.py, google_maps.py
│   │   ├── kyc/                     # manual.py, cashfree_vrs.py
│   │   ├── notifications/           # dev_console.py, whatsapp_email.py, msg91_dlt.py
│   │   ├── compliance/              # lr_pdf.py, gsp_ewaybill.py
│   │   ├── insurance/               # partner_api.py
│   │   └── storage/                 # s3.py (MinIO / R2 / AWS S3 pre-signed URLs)
│   ├── modules/
│   │   ├── identity/                # Firebase UID -> Postgres user sync, roles, profiles
│   │   ├── providers/               # Business KYC, vehicle permits, Tier 1 / Tier 2 verification
│   │   ├── fleet/                   # TransportAssets (internal dims, door dims, clearance, payload)
│   │   ├── journeys/                # Routes (PostGIS LineString), stops, ETD/ETA
│   │   ├── capacity/                # CapacityListings, CapacityAllocations, CapacityFloorRects
│   │   │   └── packing/             # floor_2d.py (rectpack + stack-to-column + locked zones)
│   │   ├── cargo/                   # CargoRequirements, CargoPackages, commodity attributes
│   │   ├── matching/                # Stage-1 PostGIS query + Stage-2 2D packing + chargeable weight rank
│   │   ├── bookings/                # Hold creation, state transitions, cancellation, LR retrieval
│   │   ├── payments/                # Orders, webhook deduplication, late-webhook refund, ledger
│   │   ├── tracking/                # Driver manifest, pickup weight/photo verify, milestones, OTP POD
│   │   ├── communications/          # Booking-scoped chat + SSE stream + notification dispatch
│   │   └── admin_trust/             # Verification decisions, disputes, reviews, audit logs
│   └── workers/
│       ├── main.py                  # ARQ WorkerSettings
│       ├── hold_sweeper.py          # 30s cron releasing expired holds & floor rects
│       ├── reconciliation.py        # Delayed webhook / payout settlement jobs
│       └── compliance_alerts.py     # Vehicle RC/Permit/Insurance expiry alerts
├── alembic/                         # Database migrations
├── tests/                           # unit/, integration/, concurrency/
└── docker-compose.yml
```

### Architectural Rules
- **Async Session Rule:** Always configure `async_sessionmaker(..., expire_on_commit=False)` so reading ORM attributes after `commit()` never triggers `MissingGreenlet`.
- **Lock Boundary Rule:** Never call external HTTP APIs (Razorpay, Maps, S3, WhatsApp) while holding a PostgreSQL `FOR UPDATE` row lock. Commit the DB state first, then invoke the external service.
- **No Raw Vendor Leakage:** Domain modules import only from `app.integrations.base` and `app.integrations.factory`.

---

## 3. Database Architecture & Data Integrity

### 3.1 Core Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o| provider_profiles : owns
    users ||--o{ cargo_requirements : creates
    users ||--o{ bookings : places

    provider_profiles ||--o{ provider_documents : submits
    provider_profiles ||--o{ transport_assets : operates

    transport_assets ||--o{ journeys : performs
    journeys ||--o{ capacity_listings : publishes

    capacity_listings ||--o{ capacity_allocations : reserves
    capacity_allocations ||--o{ capacity_floor_rects : occupies

    cargo_requirements ||--o{ cargo_packages : contains
    capacity_listings ||--o{ bookings : fulfills
    cargo_requirements ||--o{ bookings : books
    bookings ||--o| capacity_allocations : holds

    bookings ||--o{ payment_orders : initiates
    bookings ||--o{ payment_ledger : records
    bookings ||--o{ shipment_milestones : logs
    bookings ||--o| delivery_proofs : completes
```

### 3.2 Unit, Precision & Constraint Standards
| Data Type | Storage Type | Unit / Standard | Why |
| :--- | :--- | :--- | :--- |
| **Linear Dimensions** | `INT` | Millimetres (`mm`) | Zero float rounding errors |
| **Floor Area & Volume** | `BIGINT` | `mm²` and `cm³` | Prevents 32-bit `INT` overflow (`67 m³` overflows `int32` in `mm³`) |
| **Weight** | `BIGINT` | Grams (`g`) | Exact integer arithmetic |
| **Money / Pricing** | `BIGINT` | Paise (`INR × 100`) | Accurate tax, commission & refund splits |
| **Timestamps** | `TIMESTAMPTZ` | UTC | Displayed in `Asia/Kolkata` (IST) at UI/notification layer |
| **Geo / Routes** | `GEOGRAPHY(LineString, 4326)` / `Point` | WGS84 | Accurate meter-based `ST_DWithin` across all of India |

**Database-Level Guardrails:**
- `CHECK (allocated_weight_grams <= usable_weight_grams)` on `capacity_listings`.
- `CHECK (allocated_floor_area_mm2 <= usable_floor_area_mm2)` on `capacity_listings`.
- Unique `idempotency_key` on `bookings` and `payment_orders`.
- Unique `gateway_event_id` on `webhook_events`.
- **Append-Only Tables (`INSERT` only):** `payment_ledger`, `booking_status_history`, `verification_history`, `webhook_events`, `audit_logs`.

---

## 4. Two-Stage Matching & 2D Floor Bin-Packing Architecture

### 4.1 Stage 1: Fast PostGIS & Scalar Hard Filter (SQL)
Eliminates ~95% of listings in `< 15 ms` using indexed PostGIS and integer filters before touching Python geometry code:
1. **Corridor Alignment:**
   - `ST_DWithin(j.route_geom, :pickup_pt, :pickup_radius_m)`
   - `ST_DWithin(j.route_geom, :drop_pt, :drop_radius_m)`
   - `ST_LineLocatePoint(j.route_geom::geometry, :pickup_pt::geometry) < ST_LineLocatePoint(j.route_geom::geometry, :drop_pt::geometry)` (ensures pickup happens before drop along the highway route).
2. **Schedule & Cut-off:** `cl.status = 'OPEN'` and `cl.cut_off_at > NOW()`.
3. **Commodity Compatibility:** Matches accepted cargo types and excludes incompatible co-loads (e.g., `odorous`/`hazmat` vs. `food_grade`).
4. **Scalar Lower Bounds:**
   - `(cl.usable_weight_grams - cl.allocated_weight_grams) >= :cargo_weight_grams`
   - `(cl.usable_floor_area_mm2 - cl.allocated_floor_area_mm2) >= :min_footprint_mm2`
   - Largest single package fits inside `asset.door_width_mm`, `asset.door_height_mm`, and `cl.usable_height_mm`.

Top ~30 candidates proceed to Stage 2.

### 4.2 Stage 2: 2D Floor Bin-Packing Pipeline (`floor_2d.py`)
```mermaid
flowchart LR
    P["Cargo Packages (L, W, H, Qty, Stackable, Rotate)"] --> V["Door & Height Check"]
    V --> S["Stack-to-Column Reduction"]
    S --> L["Load Active capacity_floor_rects (OFFLINE / LOADED locked)"]
    L --> I["Try Incremental Fit in Remaining Free Space"]
    I -->|Fits| R["Return (x_mm, y_mm, l_mm, w_mm, rotated) + Chargeable Price"]
    I -->|Fails & Unlocked Rects Exist| RP["Try Pre-Dispatch Re-Pack Around Locked Zones"]
    RP -->|Fits| R
    RP -->|Fails| X["Reject Listing (Infeasible)"]
```

**Key Packing Rules:**
- **Stack-to-Column Conversion:**
  - If `is_stackable == False`: $1\text{ package} = 1\text{ floor column}$.
  - If `is_stackable == True`: $k = \min(\lfloor H_{\text{usable}} / h_p \rfloor, \text{max\_stack\_layers})$, requiring $\lceil N / k \rceil$ floor columns.
- **Clearance Margin:** Usable floor dimensions subtract `clearance_mm` (default `30 mm`) on length and width.
- **Axle / Loading Order:** Sort heavier rectangles toward `x = 0` (cab bulkhead) using **Guillotine (`GuillotineBssfSas`)** so loaders stack cleanly from front to tailgate.
- **Locked Offline / Loaded Space:** `OFFLINE_OCCUPANCY` (e.g., first 4 ft occupied from cab) and `LOADED` bookings have `is_locked = True` and never move.

---

## 5. Booking Lifecycle, Hold Concurrency & Payment Flow

### 5.1 Booking State Machine
```mermaid
stateDiagram-v2
    [*] --> RESERVED: Hold acquired (10 min TTL)
    RESERVED --> PAYMENT_PENDING: Gateway order created
    RESERVED --> EXPIRED: Hold TTL elapsed (ARQ sweeper)
    RESERVED --> CANCELLED: Trader cancels

    PAYMENT_PENDING --> CONFIRMED: Webhook payment.captured (hold active)
    PAYMENT_PENDING --> EXPIRED: Hold TTL elapsed + payment failed
    PAYMENT_PENDING --> EXPIRED_REFUND_PENDING: Late webhook & space taken -> Auto-refund

    CONFIRMED --> LOADED: Driver QR scan + scale weight & photos
    CONFIRMED --> CANCELLED: Cancellation rules + refund
    LOADED --> IN_TRANSIT: Dispatch milestone
    IN_TRANSIT --> DELIVERED: Recipient OTP + POD photo
    DELIVERED --> DISPUTED: Claim raised within window
```

### 5.2 Concurrency-Safe Hold & Late-Webhook Sequence
```mermaid
sequenceDiagram
    actor Trader
    participant API as FastAPI Booking Service
    participant DB as PostgreSQL (Row Lock)
    participant PGW as Razorpay / Cashfree
    participant Worker as ARQ Worker

    Trader->>API: POST /bookings/holds (Idempotency-Key)
    API->>DB: BEGIN + SELECT capacity_listing FOR UPDATE
    API->>API: Run 2D Floor Packer against active floor_rects
    alt Infeasible
        API->>DB: ROLLBACK
        API-->>Trader: 409 Conflict (Space filled)
    else Fits
        API->>DB: Insert Booking(RESERVED), Allocation(HOLD, 10m), FloorRects + COMMIT
        API-->>Trader: 201 Created (booking_id, hold_expires_at)
    end

    Trader->>API: POST /payments/orders
    API->>PGW: Create Order (expire_by = hold_expires_at)
    PGW-->>API: gateway_order_id
    API->>DB: Update Booking -> PAYMENT_PENDING

    PGW->>API: POST /payments/webhooks (payment.captured)
    API->>API: Verify HMAC Signature
    API->>DB: Insert webhook_events (dedup) + Lock Booking & Listing
    alt Hold still active
        API->>DB: Promote HOLD -> CONFIRMED, Ledger CREDIT(ESCROW)
        API->>Worker: Enqueue LR PDF/QR + WhatsApp/Email Alerts
    else Hold expired
        API->>API: Re-run 2D Packer
        alt Space still free
            API->>DB: Re-allocate FloorRects + Confirm Booking
        else Space taken by another trader
            API->>DB: Mark EXPIRED_REFUND_PENDING + Ledger REFUND
            API->>Worker: Enqueue automatic gateway refund + Trader alert
        end
    end
```

---

## 6. Phased External Integration Architecture

All external APIs sit behind `Protocol` interfaces in `app/integrations/base.py` and are resolved at runtime via `app/integrations/factory.py`:

| Interface (`Protocol`) | Phase 1 Adapter (MVP) | Phase 1.5 / 2 Adapter (Production) | Sync vs Async |
| :--- | :--- | :--- | :--- |
| `PaymentGateway` | `RazorpaySandbox` / `CashfreeSandbox` | `RazorpayRoute` / `CashfreeEasySplit` | Sync Order; Async Webhook + Payout |
| `MapsProvider` | `OsrmOsmProvider` (+ Postgres `geocode_cache`) | `MapplsProvider` / `GoogleMapsProvider` | Sync (5s `httpx` timeout) |
| `ObjectStorage` | `S3Storage` (MinIO local / Cloudflare R2) | `S3Storage` (AWS S3 / R2) | Pre-signed URLs (direct browser upload) |
| `IdentityProvider` | **Firebase Auth** (Phone `+91` OTP, Google, Email) + `firebase-admin` | Same in Production (with Custom Claims role sync) | Client SDK + Sync verify |
| `NotificationSender` | `WhatsAppEmailSender` / `DevConsole` (Booking alerts & POD OTP) | `Msg91DltSmsSender` (POD OTP fallback) | Async via ARQ Worker |
| `KYCVerifier` | `ManualAdminReview` | `CashfreeVRS` / `SandboxCoIn` | Async via ARQ Worker |
| `ComplianceProvider` | `InternalLrPdfGenerator` | `GspEwayBillProvider` | Async LR PDF; Sync/Pre-load E-Way check |
| `InsuranceProvider` | `DeclaredValueOnly` | `Digit` / `ICICILombard` API | Sync Quote; Async Policy Issue |

**Integration Resilience Rules:**
- Every outbound HTTP call uses `httpx.AsyncClient` with strict `5.0s` timeouts and exponential backoff retries inside ARQ jobs.
- `geocode_cache` stores `(normalized_query_hash -> lat, lng, formatted_address)` in PostgreSQL to cut Maps API costs.

---

## 7. Mobile-First Frontend Architecture (React SPA / PWA)

Designed primarily for **360px–430px smartphone screens** (with responsive desktop layouts for Admin/Dispatcher operations):

- **Core Stack:** React + TypeScript + Vite + Tailwind CSS + `shadcn/ui` + TanStack Query + React Hook Form + Zod + `vite-plugin-pwa`.
- **Type Contract Sync:** `openapi-typescript` generates TypeScript interfaces directly from FastAPI's `/openapi.json`, guaranteeing zero schema drift across booking, packing, and SVG layout models.
- **Navigation Pattern:**
  - **Mobile (< 768px):** Fixed bottom navigation bar (max 4–5 primary tabs per role) + slide-up **Bottom Sheets** for search filters, package calculator, and 10-minute checkout timer.
  - **Desktop ($\ge$ 1024px):** Adaptive sidebar layout for Admin moderation & Provider fleet management.
- **Portrait 2D Truck Floor Component (`<TruckFloorMap />`):**
  - Renders an SVG with **cab at top (`x = 0`) and tailgate at bottom (`x = usable_length_mm`)**, fitting naturally in vertical mobile scroll.
  - Tapping any colored block opens a bottom sheet showing booking ID, commodity, stack count, weight, and pickup status.
- **Driver Field Capabilities:** Mobile camera access (`<input capture="environment">`) for pre-loading condition photos, POD delivery photos, and in-browser QR scanning (`html5-qrcode` / BarcodeDetector API).

---

## 8. Security, Authorization & Verification

### 8.1 Security Controls
- **Authentication (Firebase Auth + PostgreSQL Mapping):**
  1. React PWA authenticates users via **Firebase JS SDK** (Phone `+91` OTP—avoiding TRAI DLT setup for login—plus Google Sign-In / Email).
  2. Client sends `Authorization: Bearer <firebase_id_token>` on API requests.
  3. FastAPI verifies the signature, expiry, and revocation status server-side via `firebase_admin.auth.verify_id_token(token, check_revoked=True)` (run in threadpool or cached public-key check).
  4. FastAPI resolves `firebase_uid` to the internal PostgreSQL `users` row (`id` UUID, `role`, `is_active`), keeping all foreign keys (`bookings`, `provider_profiles`) decoupled from Firebase.
  5. **Login OTP vs. POD OTP:** Firebase handles **user login OTP**; recipient **Proof-of-Delivery (POD) OTP** remains a transactional shipment verification code stored in `delivery_proofs` and dispatched via `NotificationSender` (WhatsApp/SMS).
- **RBAC + IDOR Prevention:** Never trust client-supplied roles. Every endpoint enforces PostgreSQL `user.role` and resource ownership (`booking.trader_id == user.id`, `asset.provider_id == provider.id`). Optionally mirror roles to Firebase Custom Claims for instant UI routing.
- **Driver Isolation:** Driver tokens are scoped strictly to assigned `journey_id` manifests; financial/revenue fields are stripped at the Pydantic response-schema level.
- **Private Media Access:** KYC documents, LRs, and POD photos are stored in private S3 buckets and served exclusively via short-lived (e.g., 5-minute) pre-signed URLs after authorization checks.

### 8.2 Verification & Testing Strategy
- **Unit Tests (`tests/unit/`):** Deterministic 2D packing edge cases (non-stackable columns, rotation lock, clearance overflow, locked offline zones, axle sorting).
- **Integration Tests (`tests/integration/`):** Full lifecycle (`Apply -> Verify -> Asset -> Journey -> Search -> Hold -> Webhook -> Pickup Verify -> OTP POD -> Ledger`).
- **Concurrency Stress Test (`tests/concurrency/`):** `pytest-asyncio` spawns 20–50 concurrent `POST /bookings/holds` requests competing for the last remaining floor space on a listing and asserts **exact 1 success, 0 overbookings, and intact DB constraints**.

---

## 9. Deployment Architecture

### 9.1 Local Development (`docker-compose.yml`)
| Container | Image | Purpose |
| :--- | :--- | :--- |
| `db` | `postgis/postgis:16-3.4` | Transactional DB + spatial corridor queries |
| `redis` | `redis:7-alpine` | ARQ queue, search cache, SSE pub/sub |
| `minio` | `minio/minio` | Local S3-compatible bucket |
| `api` | Python FastAPI (`uvicorn`) | HTTP REST & SSE server |
| `worker` | Python `arq` worker | Hold sweeper, webhooks, PDFs, alerts |

### 9.2 Production Topology
- **Edge / Ingress:** HTTPS TLS termination (Cloudflare / Nginx / Caddy) + Gzip/Brotli compression (critical for 4G highway mobile users).
- **Compute:** Stateless horizontally scalable FastAPI containers + dedicated ARQ worker replicas.
- **Managed Data:** Managed PostgreSQL + PostGIS with daily automated snapshots & Point-in-Time Recovery (PITR), managed Redis, and Cloudflare R2 / AWS S3.
- **Observability:** Structured JSON logging with `correlation_id`, health checks (`/healthz`, `/readyz`), and error alerting.
