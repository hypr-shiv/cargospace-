# CargoShare — Mobile-First Frontend Architecture (`frontend.md`)

This document specifies the frontend architecture, mobile-first layout system, component patterns, API integration, and PWA field capabilities for **CargoShare** (Pan-India Road Freight Marketplace).

Reference documents: [prd.md](./prd.md) | [architecture.md](./architecture.md) | [phase.md](./phase.md)

---

## 1. Frontend Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Framework & Build** | React + TypeScript + Vite | Fast HMR, strict type safety, small mobile bundles |
| **PWA & Offline** | `vite-plugin-pwa` | Installable mobile web app + offline caching for Driver manifests |
| **Styling & Sheets** | Tailwind CSS + `shadcn/ui` + `vaul` | Mobile-first design system + native-feel bottom sheets/drawers |
| **Server State** | `TanStack Query v5` | Caching, background refetch, SSE invalidation, query persistence |
| **Forms & Validation** | `React Hook Form` + `Zod` | Multi-step Cargo Calculator, KYC wizard, and field forms |
| **API Contract** | `openapi-typescript` + `openapi-fetch` | Auto-generated TypeScript types from FastAPI `/openapi.json` |
| **Authentication** | `firebase/auth` (Firebase JS SDK) | `+91` Phone OTP, Google Sign-In, Email login, automatic token refresh |
| **Maps, QR & Media** | `MapLibre GL` + `html5-qrcode` + `browser-image-compression` | Route previews, pickup QR scanning, `<350 KB` 4G photo compression |

---

## 2. Feature-First Directory Structure (`frontend/src/`)

```text
frontend/src/
├── app/
│   ├── main.tsx
│   ├── router.tsx                   # Role-guarded routes (/trader, /provider, /driver, /admin)
│   ├── providers.tsx                # QueryClientProvider + Firebase AuthProvider + PWA prompt
│   └── layouts/
│       ├── MobileShell.tsx          # 360px-430px primary frame, slim header, sticky bottom nav
│       └── AdminShell.tsx           # Bottom nav on mobile; collapsible sidebar on lg: desktop
├── shared/
│   ├── api/
│   │   ├── client.ts                # openapi-fetch instance + Firebase ID token middleware
│   │   └── schema.d.ts              # Generated from FastAPI /openapi.json
│   ├── components/
│   │   ├── TruckFloorMap.tsx        # Portrait 2D SVG truck-bed map (cab top -> tailgate bottom)
│   │   ├── HoldCountdown.tsx        # Server-synced 10-min checkout reservation timer
│   │   ├── PhotoCapture.tsx         # Mobile camera capture + compression + S3 pre-signed PUT
│   │   ├── QrScannerSheet.tsx       # Camera QR scanner bottom sheet for Driver pickup
│   │   └── ChatThread.tsx           # Booking-scoped chat + SSE live event stream
│   └── lib/
│       ├── firebase.ts              # Firebase init + Phone OTP (RecaptchaVerifier) helpers
│       ├── units.ts                 # UI <-> API conversions (kg/grams, cm|ft/mm, ₹/paise, IST/UTC)
│       └── storage.ts               # IndexedDB persistence helpers for offline driver manifest
└── features/
    ├── auth/                        # Login (Phone OTP / Google), Role selection, POST /auth/sync
    ├── trader/                      # Cargo Builder, Corridor Search, Checkout Sheet, Tracking, LR/QR
    ├── provider/                    # KYC Upload, Fleet Dims, Journey & Offline Slider, Loading Plan
    ├── driver/                      # High-contrast Field UI: Manifest, QR Verify, Milestones, POD OTP
    └── admin/                       # Provider verification queue, S3 doc preview, Disputes split-view
```

---

## 3. Mobile-First Layout & Navigation Architecture

### 3.1 Viewport & Shell Rules
- **Primary Viewport:** Designed for **`360px–430px`** smartphones inside a clean `max-w-md mx-auto min-h-dvh` frame on mobile (`lg:` expands smoothly for Provider Fleet & Admin).
- **Touch Targets:** Minimum `44px × 44px` (`min-h-11`) for all buttons, tabs, and interactive map blocks.
- **No Wide Tables on Mobile:** All search results, bookings, and queues render as **stacked mobile cards**; detailed filters, checkout, and previews open inside **Bottom Sheets (`vaul` Drawer)**.

```text
┌─────────────────────────────┐
│ CargoShare        [TRADER]  │  <- Slim sticky top bar (48px)
├─────────────────────────────┤
│                             │
│  Card Feed / Stepper Form / │
│  Portrait 2D Truck Map      │  <- Scrollable body (pb-20)
│                             │
├─────────────────────────────┤
│ [Search][Cargo][Trips][Me]  │  <- Sticky Bottom Tab Bar (56px)
└─────────────────────────────┘
```

### 3.2 Role-Based Navigation & Routes
| Role | Route Prefix | Bottom Tabs (Mobile) | Key Capabilities |
| :--- | :--- | :--- | :--- |
| **Trader** | `/trader` | `Search`, `Cargo`, `Bookings`, `Account` | Cargo builder, corridor search, 2D fit preview, 10-min hold checkout, tracking, LR/QR, chat |
| **Provider** | `/provider` | `Journeys`, `Publish`, `Bookings`, `Fleet` | KYC upload, truck dims, route & offline space slider, 2D loading plan, payouts |
| **Driver** | `/driver` | `Manifest`, `Scan QR`, `Deliver` | High-contrast field UI: QR pickup verify (weight + photos), milestones, recipient OTP POD |
| **Admin** | `/admin` | `Queue`, `Bookings`, `Disputes`, `Stats` | KYC review, document inspection, live holds/ledger monitor, dispute resolution |

---

## 4. Core Component & Screen Specifications

### 4.1 Portrait 2D Truck Floor Map (`<TruckFloorMap />`)
Because phones are tall, the 2D truck bed renders **vertically (portrait)**:
- **Coordinate Mapping:**
  - Backend stores `x_mm` along truck length (`0` = cab bulkhead $\rightarrow$ `usable_length_mm` = tailgate) and `y_mm` across width (`0` $\rightarrow$ `usable_width_mm`).
  - Portrait SVG maps: `svgX = rect.y_mm`, `svgY = rect.x_mm`, `svgWidth = rect.width_mm`, `svgHeight = rect.length_mm` inside `viewBox="0 0 {usable_width_mm} {usable_length_mm}"`.
- **Visual States:**
  - **Locked Offline (`OFFLINE_OCCUPANCY`):** Diagonal hatched gray block (`Cab Side Locked`).
  - **Confirmed Bookings (`CONFIRMED` / `LOADED`):** Solid slate/blue blocks with booking ref & stack badge (e.g., `×3`).
  - **Active Hold (`HOLD`):** Dashed amber block.
  - **Candidate Fit (Search Preview):** Highlighted emerald block showing exactly where the trader's cargo will be loaded.
- **Interaction:** Tapping any block opens a compact **Bottom Sheet** displaying booking ID, commodity, weight, stack height, and pickup status.

### 4.2 Auth & Role Sync Flow (`features/auth/`)
1. User authenticates via **Firebase JS SDK** (`+91` Phone OTP or Google Sign-In).
2. Frontend calls `POST /api/v1/auth/sync` with `Authorization: Bearer <firebase_id_token>`.
3. FastAPI returns `{ user_id, role, provider_status }`.
4. `openapi-fetch` middleware injects `await auth.currentUser?.getIdToken()` on every API call; on `401 Unauthorized`, it retries once with `getIdToken(true)` before routing to `/login`.

### 4.3 Trader: Cargo Builder, Search & 10-Min Checkout
- **3-Step Cargo Form:**
  1. Commodity category + visual toggle cards (`Stackable`, `Allow 90° Rotation`, `Fragile`).
  2. Package dims in **`cm` or `ft`** (converted to `mm`), weight in **`kg`** (converted to `grams`), and quantity.
  3. Pickup & Drop city/PIN autocomplete + preferred date window.
- **Checkout Bottom Sheet:**
  - Triggers `POST /api/v1/bookings/holds` with a UUID `Idempotency-Key` generated per checkout session.
  - `<HoldCountdown />` computes remaining seconds strictly from server `hold_expires_at` (UTC) to avoid phone clock skew.
  - Opens Razorpay/Cashfree mobile payment modal (supports native UPI apps on Android/iOS).

### 4.4 Provider: Offline Space Slider & Fleet Management
- **Offline Space Slider:** When publishing capacity, a visual slider (*"Occupied length from cab: 0 ft – 32 ft"*) updates `<TruckFloorMap />` in real time so providers immediately see the locked gray bulkhead zone before publishing.
- **Document Capture:** KYC & truck docs (RC, National/State Permit, Fitness, Insurance) use `<PhotoCapture />` to compress and `PUT` directly to MinIO/S3 pre-signed URLs.

### 4.5 Driver Field Mode (`/driver`)
Built for outdoor sunlight, gloved/quick taps, and patchy 4G:
- **Zero Financial Noise:** Displays only stops, cargo counts, QR verification, and POD controls.
- **Pickup Verification:** `QrScannerSheet` scans the trader's QR $\rightarrow$ driver enters **actual scale weight** (auto-highlights if `> ±5%` discrepancy) + captures 2 loading photos $\rightarrow$ submits `pickup-verify`.
- **Recipient POD OTP:** Driver taps **"Send Delivery OTP"** $\rightarrow$ enters recipient's WhatsApp/SMS OTP + takes delivery photo $\rightarrow$ marks `DELIVERED`.

---

## 5. Mobile Performance, Units & Offline Rules

1. **Unit Boundary Discipline (`shared/lib/units.ts`):**
   - Users enter `kg`, `cm` / `ft`, and see `₹` and `IST`.
   - Convert to `grams`, `mm`, `paise`, and `UTC` strictly inside `units.ts` at API boundaries—never inline math inside UI components.
2. **4G Highway Photo Compression (`PhotoCapture.tsx`):**
   - Compress camera photos client-side via `browser-image-compression` (`maxSizeMB: 0.35`, `maxWidthOrHeight: 1600`, `useWebWorker: true`) before uploading to S3/MinIO.
3. **Offline Driver Manifest Caching:**
   - Persist `/api/v1/driver/journeys/*/manifest` in IndexedDB via TanStack Query's `persistQueryClient` + PWA service worker so loading plans remain accessible inside basement warehouses or highway dead zones.
4. **Real-Time Chat & Status Updates:**
   - Connect `EventSource` (SSE) to `/api/v1/bookings/{id}/messages/stream` (passing short-lived auth or fetch-based SSE) and fall back cleanly to 10-second polling when backgrounded on mobile browsers.

---

## 6. Frontend Testing & Quality Gates

- **Unit Tests (`Vitest`):** Test `shared/lib/units.ts` conversions (`mm`/`cm`/`ft`, `paise`/`₹`), `HoldCountdown` UTC math, and `TruckFloorMap` SVG coordinate scaling.
- **Mobile E2E Tests (`Playwright` at `390×844`):**
  - Trader flow: Cargo entry $\rightarrow$ Corridor search $\rightarrow$ 2D Truck SVG preview $\rightarrow$ Hold countdown $\rightarrow$ Sandbox payment.
  - Provider flow: Truck dims $\rightarrow$ Journey + Offline slider $\rightarrow$ Loading plan inspection.
  - Driver flow: Manifest load (including offline cache check) $\rightarrow$ Pickup photo/weight verify $\rightarrow$ POD OTP completion.
- **Type Check Gate:** Run `openapi-typescript` against FastAPI `/openapi.json` + `tsc --noEmit` in CI to guarantee zero frontend/backend contract drift.
