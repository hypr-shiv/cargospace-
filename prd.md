# CargoShare — Product Requirements & Technical Architecture Document (PRD v2.0)

**Product Name:** CargoShare  
**Category:** B2B Digital Freight-Capacity Marketplace & Logistics Workflow Platform  
**Geography:** Pan-India (All-India Intercity & Interstate Road Corridors)  
**Initial Transport Mode:** Road Freight (Shared / Part-Truckload & LTL Capacity)  
**Backend Architecture:** Python FastAPI Modular Monolith + PostgreSQL/PostGIS + Redis/ARQ + S3  

---

## 1. Executive Summary & Product Vision

**CargoShare** is a centralized B2B marketplace where small and mid-sized exporters, traders, and manufacturers discover, validate, reserve, pay for, and track unused cargo space from verified logistics providers based on **actual physical cargo dimensions, weight, stackability, route corridor, and handling requirements**.

Rather than functioning as a simple directory or container search board, CargoShare connects four core workflows in one trusted system:
1. **Capacity Publishing:** Logistics providers publish unused space on scheduled journeys (accounting for any existing offline cargo).
2. **Cargo Specification:** Traders describe exact package dimensions, weight, stackability, rotation rules, commodity type, and pickup/drop requirements.
3. **Physical Matching:** A two-stage deterministic engine (PostGIS corridor filtering + **2D Floor Bin-Packing**) verifies true physical fit and ranks options.
4. **Trusted Execution:** Concurrency-safe holds, escrow payments, digital Lorry Receipts (LR/QR), driver pickup verification, live milestones, and OTP-verified Proof of Delivery (POD).

### Core Architectural Principle
Never conflate transport supply, journey capacity, reservations, and physical execution into a single record. CargoShare strictly separates:
- **Transport Asset:** The physical vehicle/container (`internal_length_mm`, `internal_width_mm`, `internal_height_mm`, `door_dims`, `max_payload_grams`).
- **Journey:** A scheduled trip along a geographic route (`route_geom` PostGIS `LineString`, ETD/ETA).
- **Capacity Listing:** Monetizable space for a specific journey, backed by an allocation ledger and 2D floor layout.
- **Cargo Booking & Shipment:** A trader's commercial contract, payment ledger, and operational execution state.

---

## 2. Target Users & Application Scope

CargoShare is delivered as a **mobile-first responsive React SPA / PWA** (designed primarily for 360px–430px smartphone viewports with bottom-tab navigation, touch-friendly cards, camera/QR support, and adaptive desktop breakpoints for Admin/Dispatcher work) with role-based routes (`/trader`, `/provider`, `/driver`, `/admin`) backed by strict RBAC and resource-ownership checks.

**Mobile Layout Standards:**
- **Navigation:** Sticky bottom navigation bar for primary Trader, Provider, and Driver actions; collapsible drawer/sidebar on larger screens.
- **Data Views:** Card-based mobile lists and bottom sheets (no horizontal-scrolling wide tables on mobile).
- **2D Truck Floor Map:** Portrait/vertical-oriented responsive SVG truck bed (cab at top, tailgate at bottom) with tap-to-inspect booking blocks.
- **Field Capture:** Native mobile camera integration for KYC document photos, QR scanning, pre-loading photos, and POD capture.

### 2.1 Trader Application (`/trader`)
- Self-service registration, business profile, and GSTIN (optional/required per invoice rules).
- Cargo requirement builder & package calculator (weight, $L \times W \times H$, quantity, stackability, `can_rotate`, fragile/handling flags, commodity category).
- Corridor capacity search with comparison (price, departure/ETA, provider trust tier, **2D truck floor preview**).
- Concurrency-safe booking checkout (10-minute hold timer) + Razorpay/Cashfree payment.
- Digital Consignment Note (LR) & QR code download, live shipment tracking, booking-scoped chat, OTP-based delivery confirmation, verified reviews, and dispute filing.

### 2.2 Logistics Provider / Dispatcher Application (`/provider`)
- Registration, business KYC submission, and per-vehicle compliance docs (RC, National/State Commercial Permit, Fitness Certificate, Insurance with expiry tracking).
- Fleet & asset management (internal usable dimensions, door dimensions, loading clearance margin, max payload).
- Journey creation (origin, destination, stops/corridor, departure & arrival times).
- Capacity publishing with **offline occupancy support** (e.g., first 4 ft from cab already loaded offline) and pricing rules (`price_per_kg`, `price_per_cbm`, chargeable weight).
- Interactive **2D Truck Floor Loading Plan (SVG)** showing exact `(x, y, l, w)` placement of all confirmed bookings.
- Booking management, driver assignment, booking-scoped chat, and escrow settlement/payout reports.

### 2.3 Driver / Field Operator Application (`/driver`)
*Mobile-first view (OTP or journey magic-link login), isolated from provider revenue/financial data:*
- View assigned journey loading manifest & 2D floor layout.
- Scan trader booking QR code at pickup/hub.
- **Pickup Verification:** Record actual scale weight, package count, and pre-loading condition photos before transitioning `CONFIRMED -> LOADED` (prevents weight under-declaration fraud and false damage claims).
- Record transit milestones (`IN_TRANSIT`, hub checkpoints).
- **Proof of Delivery (POD):** Trigger recipient OTP + capture delivery photo/signature to complete `DELIVERED`.

### 2.4 Administrator Application (`/admin`)
- Provider verification queue (Tier 1 manual doc review & Tier 2 automated/inspected approval).
- Vehicle document expiry monitoring & listing moderation.
- Live booking, hold-expiry, payment webhook, and escrow settlement monitoring.
- Dispute resolution workflow (using pickup vs. delivery photo evidence) and refund authorization.
- Platform operational & matching analytics.

---

## 3. Core Innovations & Domain Rules

### 3.1 Physical Capacity & 2D Floor Bin-Packing Engine
Pure volume calculations ($V = L \times W \times H$) cause **overbooking** when cargo is non-stackable because empty air above a non-stackable crate cannot be used by other shipments. CargoShare solves this using a **2D Floor Bin-Packing** engine (`app/modules/capacity/packing/`):

1. **Physical Door & Height Check:** Every package must fit within the vehicle's `door_width_mm`, `door_height_mm`, and `usable_height_mm`.
2. **Vertical Stack-to-Floor Column Conversion:**
   - **Non-stackable (`is_stackable = False`):** Each package claims 1 floor column of `(length_mm, width_mm)`.
   - **Stackable (`is_stackable = True`):** Compute stackable layers $k = \min(\lfloor H_{\text{usable}} / h_p \rfloor, \text{max\_stack\_layers})$ and create $\lceil N / k \rceil$ floor columns.
3. **2D Floor Packing (`rectpack` — Guillotine / MaxRects):**
   - Usable floor subtracts a configurable `clearance_mm` (default `30 mm`) so cargo is never packed to zero tolerance.
   - Respects `can_rotate` (90° rotation allowed for cartons/sacks, disabled for directional pallets/machinery).
   - Sorts heavier items toward `x = 0` (front/cab) for axle balance and realistic loading order.
4. **Locked Zones & Re-Packing Rules:**
   - `OFFLINE_OCCUPANCY` and physically `LOADED` allocations are marked `is_locked = True` and never move.
   - **Incremental Placement First:** New bookings pack into remaining free space so confirmed layouts don't jump unexpectedly.
   - **Pre-Dispatch Re-Pack Fallback:** If incremental fails and unlocked items can be rearranged before loading, re-pack unlocked items around locked zones.
5. **Visual Output:** Placed coordinates `(x_mm, y_mm, length_mm, width_mm, rotated)` are persisted in `capacity_floor_rects` and rendered as a live top-down SVG map in React.

### 3.2 Two-Stage Smart Matching Engine
- **Stage 1 — Fast SQL / PostGIS Hard Filter (<15 ms):**
  - Corridor match via `ST_DWithin` on `journey.route_geom` (`LineString`) and `ST_LineLocatePoint(route_geom, pickup) < ST_LineLocatePoint(route_geom, drop)` (enables along-route highway corridor pickups and drops across India without requiring exact city-string equality).
  - Active window (`cut_off_at > NOW()`).
  - Commodity compatibility & exclusion matrix (e.g., prevent co-loading odorous/chemical cargo with food-grade/agricultural produce).
  - Lower-bound scalar filters (`remaining_weight >= cargo_weight`, `remaining_floor_area >= min_footprint_area`, max package dims $\le$ truck dims).
- **Stage 2 — 2D Bin-Packing Verification & Ranking (Python):**
  - Runs 2D Floor Bin-Packing on the top ~30 SQL candidates.
  - Computes chargeable price using $\max(\text{actual\_weight}, \text{volumetric\_weight})$.
  - Ranks feasible matches by price, departure suitability, transit time, and provider trust tier.

### 3.3 Concurrency-Safe Booking, Hold & Payment Lifecycle
**Single Source of Truth:** Inventory holds live exclusively in **PostgreSQL** (never split-brain between Redis and Postgres).

- **Booking States:**  
  `PENDING` $\rightarrow$ `RESERVED` (10-min hold) $\rightarrow$ `PAYMENT_PENDING` $\rightarrow$ `CONFIRMED` $\rightarrow$ `LOADED` $\rightarrow$ `IN_TRANSIT` $\rightarrow$ `DELIVERED`  
  Terminal/Exception states: `EXPIRED`, `CANCELLED`, `FAILED`, `EXPIRED_REFUND_PENDING`, `DISPUTED`.
- **Zero-Overbooking Hold Protocol (`POST /api/v1/bookings/holds`):**
  1. Validate `Idempotency-Key` header.
  2. Begin DB transaction and acquire `SELECT ... FROM capacity_listings WHERE id = :id FOR UPDATE`.
  3. Verify `cut_off_at`, weight, and run 2D floor packer against active `capacity_floor_rects`.
  4. Persist `Booking(RESERVED)`, `CapacityAllocation(HOLD, expires_at = now + 10 min)`, and `CapacityFloorRect` rows; update aggregate counters.
  5. **Commit DB transaction before calling external payment APIs** (never hold DB row locks during external HTTP calls).
- **Payment & Late-Webhook Protection:**
  - Gateway order passes `expire_by` aligned to `hold_expires_at`.
  - Webhook handler verifies HMAC signature and deduplicates `event_id` in `webhook_events`.
  - If a `payment.captured` webhook arrives after hold expiry: re-run 2D pack under row lock; if space is free, confirm booking; if space was taken, **automatically trigger an idempotent refund** and log in the append-only `payment_ledger`.
- **Escrow & Weight Discrepancy Rules:**
  - Funds remain in platform escrow until verified OTP POD (`DELIVERED`), settling $T+1$ minus platform commission/taxes.
  - At pickup, if actual scale weight exceeds declared weight beyond $\pm 5\%$ tolerance, driver records variance for top-up payment or rejection without provider penalty.

### 3.4 Trust, Verification & Indian Logistics Compliance
- **Tiered Provider Verification:**
  - *Tier 1 (Document Verified):* Manual admin KYC approval (PAN, GSTIN, Bank, Vehicle RC/Permit/Insurance) allows immediate listing within initial limits.
  - *Tier 2 (Automated / Physically Inspected):* Automated API verification (RC/GST/penny-drop) or inspection badge unlocks higher ranking and full limits.
- **Freight Documentation:**
  - Auto-generated **Digital Lorry Receipt (LR / Consignment Note) PDF** with booking QR code.
  - Optional `invoice_value_paise` and `eway_bill_number` (validated when value exceeds ₹50,000; automated via GSP in Phase 2).

---

## 4. Technical & Backend Architecture

### 4.1 Recommended Technology Stack
| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React + TypeScript + Tailwind CSS + `shadcn/ui` (PWA) | Mobile-first layout with role routes, bottom nav, camera/QR & vertical SVG 2D truck map |
| **API Types** | `openapi-typescript` + TanStack Query + Zod | End-to-end type sync from FastAPI OpenAPI schema |
| **Auth** | Firebase Authentication (`firebase/auth` + `firebase-admin`) | Phone `+91` OTP, Google & Email sign-in; verified server-side & mapped to Postgres `users.firebase_uid` |
| **Backend** | Python 3.12+ / FastAPI + Pydantic v2 | Modular monolith REST APIs + SSE |
| **ORM & Spatial** | SQLAlchemy 2.0 (`asyncio`, `asyncpg`) + GeoAlchemy2 + Alembic | Typed async Postgres/PostGIS + migrations |
| **2D Packing** | `rectpack` + custom locked-zone adapter | Deterministic 2D floor packing |
| **Database** | PostgreSQL 16 + PostGIS | Transactional inventory, ledger & corridor queries |
| **Cache & Queue** | Redis + `arq` (async worker) | Hold expiry sweeper, webhook jobs, PDFs, alerts |
| **Storage** | S3-compatible (MinIO local / Cloudflare R2 / AWS S3) | Private KYC, LR PDFs, pickup & POD photos |

### 4.2 Modular Monolith Repository Layout
```text
app/
├── main.py                      # FastAPI entry, lifespan, routers, exception handlers
├── core/                        # config, async database (expire_on_commit=False), security, redis, s3
├── integrations/                # Swappable external API adapters (Protocol + factory)
│   ├── base.py
│   ├── factory.py
│   ├── payments/                # razorpay.py, cashfree.py
│   ├── maps/                    # osrm_osm.py, mappls.py, google_maps.py
│   ├── kyc/                     # manual.py, cashfree_vrs.py
│   ├── notifications/           # dev_console.py, whatsapp_email.py, msg91_dlt.py
│   ├── compliance/              # lr_pdf.py, gsp_ewaybill.py
│   └── insurance/               # partner_api.py
├── modules/                     # Domain modules (models, schemas, service, router)
│   ├── identity/
│   ├── providers/
│   ├── fleet/
│   ├── journeys/
│   ├── capacity/                # includes packing/floor_2d.py
│   ├── cargo/
│   ├── matching/
│   ├── bookings/
│   ├── payments/
│   ├── tracking/
│   ├── communications/
│   └── admin_trust/
└── workers/                     # ARQ cron & async tasks (hold_sweeper, settlements, alerts)
```

### 4.3 Database Standards & Core Tables
- **Units & Precision:**
  - Dimensions: `INT` in **millimetres (`mm`)**
  - Floor Area & Volume: `BIGINT` (`int64`) in **`mm²`** and **`cm³`** (avoids 32-bit `mm³` overflow)
  - Weight: `BIGINT` in **grams (`g`)**
  - Currency: `BIGINT` in **paise (INR)**
  - Timestamps: `TIMESTAMPTZ` in **UTC** (converted to `Asia/Kolkata` at UI/notification layer)
- **Safety Constraints:**
  - `CHECK (allocated_weight_grams <= usable_weight_grams)`
  - `CHECK (allocated_floor_area_mm2 <= usable_floor_area_mm2)`
  - Append-only tables (`INSERT`-only): `payment_ledger`, `booking_status_history`, `verification_history`, `webhook_events`, `audit_logs`.

| Domain | Key Tables |
| :--- | :--- |
| **Identity** | `users` (`firebase_uid`, `role`) |
| **Provider & Fleet** | `provider_profiles`, `provider_documents`, `verification_history`, `transport_assets` |
| **Journey & Capacity** | `journeys` (`route_geom`), `capacity_listings`, `capacity_allocations`, `capacity_floor_rects` |
| **Cargo & Booking** | `cargo_requirements`, `cargo_packages`, `bookings`, `booking_status_history` |
| **Payment** | `payment_orders`, `webhook_events`, `payment_ledger`, `refunds`, `settlement_records` |
| **Operations & Trust** | `shipment_milestones`, `pickup_verifications`, `delivery_proofs` (POD OTP), `messages`, `reviews`, `disputes` |

### 4.4 Internal FastAPI Endpoint Map (`/api/v1`)
- **Auth & Identity:** Client signs in via Firebase SDK (Phone OTP / Google / Email); backend verifies ID token (`firebase-admin`) on `POST /auth/sync`, `GET /users/me`, `PATCH /users/me`
- **Provider & Fleet:** `POST /providers/apply`, `POST /providers/documents/presign`, `POST /assets`, `GET /assets`, `POST /journeys`, `POST /capacity-listings`, `GET /capacity-listings/{id}/layout`
- **Cargo & Matching:** `POST /cargo-requirements`, `POST /matching/search`
- **Bookings & Payments:** `POST /bookings/holds`, `GET /bookings`, `GET /bookings/{id}`, `GET /bookings/{id}/consignment-note`, `POST /bookings/{id}/cancel`, `POST /payments/orders`, `POST /payments/webhooks/{provider}`
- **Driver & Tracking:** `GET /driver/journeys/{id}/manifest`, `POST /driver/bookings/{id}/pickup-verify`, `POST /shipments/{id}/milestones`, `POST /shipments/{id}/pod/send-otp`, `POST /shipments/{id}/pod/verify`, `GET /shipments/{id}/tracking`
- **Chat & Admin:** `GET/POST /bookings/{id}/messages`, `GET /bookings/{id}/messages/stream` (SSE), `POST /bookings/{id}/reviews`, `POST /bookings/{id}/disputes`, `GET /admin/providers/pending`, `POST /admin/providers/{id}/decision`, `POST /admin/disputes/{id}/resolve`

---

## 5. Phased External API Integrations (Adapter Strategy)

All external vendors sit behind Python `Protocol` interfaces in `app/integrations/` and switch via `.env` configuration:

| Capability | Phase 1 (MVP / Low-Cost) | Phase 1.5 / 2 (Production Upgrade) |
| :--- | :--- | :--- |
| **Payments & Escrow** | Razorpay / Cashfree **Test Sandbox** + internal ledger | **Razorpay Route** / **Cashfree Easy Split** ($T+1$ auto-payouts) |
| **Maps & Routing** | **OSRM + Nominatim** (OSM) + Postgres `geocode_cache` | **Mappls (MapmyIndia)** or **Google Maps Routes API** |
| **Object Storage** | **MinIO** (Docker local) / **Cloudflare R2** | **AWS S3 / Cloudflare R2** with private pre-signed URLs |
| **Notifications & OTP** | **Resend / Brevo** (Email) + **WhatsApp Cloud API** / Dev OTP | **TRAI DLT SMS** (**MSG91 / 2Factor**) fallback |
| **KYC & Vehicle RC** | Manual upload + Admin review (`Tier 1`) | **Cashfree VRS / Sandbox.co.in** (PAN, GSTIN, RC, penny-drop) |
| **Freight Compliance** | Auto-generated **LR PDF + QR** + manual E-Way Bill field | **GSP E-Way Bill API** (ClearTax / Masters India) dispatch check |
| **Cargo Insurance** | Declared value / self-insured flag | **Digit / ICICI Lombard / BimaKavach** per-trip policy API |

---

## 6. Non-Functional Requirements & Security

- **Zero Double-Booking:** Enforced via PostgreSQL row locks (`FOR UPDATE`), `CHECK` constraints, and verified by an automated `pytest` async concurrency suite (20–50 parallel hold attempts for remaining truck space).
- **Security & Privacy:** Firebase Authentication (`firebase-admin` ID token verification with revocation checks), PostgreSQL-backed RBAC & strict IDOR ownership checks on every endpoint, private S3 buckets with short-lived pre-signed URLs for KYC/POD images, HMAC webhook signature validation.
- **Reliability:** `httpx.AsyncClient` strict 5s timeouts on external APIs, ARQ background retries for webhooks/notifications/payouts, and a 30-second hold-expiry sweeper.
- **Mobile-First Usability:** Built mobile-first (360px+ viewports, $\ge 44\text{ px}$ touch targets, bottom-sheet checkout/filters, installable PWA, and lightweight payloads for 4G highway networks).
- **Observability:** Structured JSON logs with `correlation_id`, centralized error tracking, and audit trails for all capacity, verification, and ledger changes.

---

## 7. Phased Roadmap & Delivery Plan

### Phase 1 — Core MVP (Pan-India Road Freight)
- Auth & RBAC (`Trader`, `Provider`, `Driver`, `Admin`)
- Tier 1 Provider KYC & Fleet/Asset management
- Journey creation (PostGIS `LineString`) + Capacity Publishing (with offline occupancy)
- Cargo Builder + Stage-1 PostGIS Corridor Filter + Stage-2 Capacity Validation (Effective Column Volume $\rightarrow$ 2D Floor Bin-Packing)
- Concurrency-safe 10-min Hold + Razorpay/Cashfree Sandbox Checkout + Late-Webhook Auto-Refund
- Digital LR/QR + Driver Pickup Check + Milestones + OTP POD
- Booking-scoped Chat (REST/SSE) + Admin Moderation & Disputes

### Phase 1.5 / 2 — Optimization & Automation
- Live Interactive 2D Truck Floor SVG Map + Re-packing Optimization
- Automated KYC/RC/Bank verification (`Cashfree VRS` / `Sandbox.co.in`)
- Mappls / Google Maps live traffic ETAs & automated $T+1$ split payouts
- Provider reliability scoring, GSP E-Way Bill validation, Cargo Insurance API, Multi-language UI (English, Hindi & major Indian regional languages)

### Phase 3 — Multi-Modal Expansion
- Sea (LCL/FCL stowage & payload rules), Rail freight, and Air cargo (volumetric weight rules)
- Multi-modal handoff planning and customs/forwarder integrations

### 16-Week Execution Schedule (Small Team: 15–20 hrs/week/dev)
- **Weeks 1–2:** DB schema, Alembic migrations, Docker Compose (`PostGIS`, `Redis`, `MinIO`), wireframes
- **Weeks 3–4:** Identity/RBAC, Provider onboarding, S3 pre-signed docs, Admin Tier 1 verification
- **Weeks 5–6:** Fleet assets, PostGIS Journeys (`OSRM` adapter), Capacity Listings & Offline occupancy
- **Weeks 7–8:** Cargo requirement forms, 2D Floor Bin-Packing engine (`floor_2d.py`), Matching Search API
- **Weeks 9–10:** Concurrency-safe Holds, Razorpay/Cashfree Orders + Webhooks, ARQ Hold Sweeper, Ledger
- **Weeks 11–12:** Digital LR/QR, Driver Pickup Verify, Milestones, OTP POD, Booking Chat (SSE), Admin Disputes
- **Weeks 13–14:** Concurrency stress tests, E2E Playwright tests, security/IDOR audit, bug fixes
- **Weeks 15–16:** Cloud deployment, HTTPS, monitoring, test-consignment demo & documentation

---

## 8. Success Metrics

| Metric | Target / Evaluation Criteria |
| :--- | :--- |
| **Overbooking Incidents** | **0** (verified via DB constraints & 50-thread concurrency tests) |
| **Matching Accuracy** | 100% physical feasibility (zero dock-fit failures in test scenarios) |
| **Search Response Time** | `< 300 ms` p95 for Stage-1 PostGIS + Stage-2 2D pack |
| **Booking Conversion** | Holds $\rightarrow$ Confirmed payment success rate & `< 5s` webhook reconciliation |
| **Provider Verification Time** | `< 24 hrs` (Tier 1 manual) / `< 1 min` (Tier 2 automated API) |
| **Truck Capacity Utilization** | % of usable floor area & weight monetized per journey |
| **Dispute Rate** | % of delivered bookings entering `DISPUTED` status |
