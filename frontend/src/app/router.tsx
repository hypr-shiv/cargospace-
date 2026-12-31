import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import {
  AlertTriangle,
  BarChart3,
  Box,
  CheckCircle2,
  ClipboardList,
  PlusCircle,
  QrCode,
  Route as RouteIcon,
  Search,
  Truck,
  User,
} from "lucide-react";
import { MobileShell } from "./layouts/MobileShell";
import { AdminShell } from "./layouts/AdminShell";
import { useAuth } from "@/features/auth/AuthContext";
import { LoginPage } from "@/features/auth/LoginPage";
import { VerificationQueuePage } from "@/features/admin/VerificationQueuePage";
import { FleetPage } from "@/features/provider/FleetPage";
import { JourneysPage } from "@/features/provider/JourneysPage";
import { PublishCapacityPage } from "@/features/provider/PublishCapacityPage";
import { BookingsPage } from "@/features/shared/BookingsPage";
import { CargoCalculatorPage } from "@/features/trader/CargoCalculatorPage";
import { SearchCapacityPage } from "@/features/trader/SearchCapacityPage";
import type { components } from "@/shared/api/schema";

type UserRole = components["schemas"]["UserRole"];

function PhasePlaceholder({
  title,
  phase,
  description,
}: {
  title: string;
  phase: string;
  description: string;
}) {
  return (
    <div className="space-y-3">
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <span className="inline-block rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
          {phase}
        </span>
        <h2 className="mt-2 text-lg font-bold text-slate-900">{title}</h2>
        <p className="mt-1 text-sm text-slate-600">{description}</p>
      </div>
    </div>
  );
}

function RoleGuard({
  allowed,
  children,
}: {
  allowed: UserRole[];
  children: React.ReactNode;
}) {
  const { profile, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-dvh items-center justify-center text-sm text-slate-500">
        Loading CargoShare...
      </div>
    );
  }
  if (!profile) {
    return <Navigate to="/login" replace />;
  }
  if (!allowed.includes(profile.role)) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function AppRouter() {
  const { signOut } = useAuth();

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />

        <Route
          path="/trader"
          element={
            <RoleGuard allowed={["TRADER"]}>
              <MobileShell
                roleLabel="Trader"
                onSignOut={signOut}
                tabs={[
                  { to: "/trader", label: "Search", icon: Search },
                  { to: "/trader/cargo", label: "Cargo", icon: Box },
                  { to: "/trader/bookings", label: "Bookings", icon: ClipboardList },
                  { to: "/trader/account", label: "Account", icon: User },
                ]}
              />
            </RoleGuard>
          }
        >
          <Route index element={<SearchCapacityPage />} />
          <Route path="cargo" element={<CargoCalculatorPage />} />
          <Route path="bookings" element={<BookingsPage />} />
          <Route
            path="account"
            element={
              <PhasePlaceholder
                title="Trader Account"
                phase="Phase 0 Active"
                description="Firebase Phone OTP / Google session synced with CargoShare."
              />
            }
          />
        </Route>

        <Route
          path="/provider"
          element={
            <RoleGuard allowed={["PROVIDER"]}>
              <MobileShell
                roleLabel="Provider"
                onSignOut={signOut}
                tabs={[
                  { to: "/provider", label: "Journeys", icon: RouteIcon },
                  { to: "/provider/publish", label: "Publish", icon: PlusCircle },
                  { to: "/provider/bookings", label: "Bookings", icon: ClipboardList },
                  { to: "/provider/fleet", label: "Fleet", icon: Truck },
                ]}
              />
            </RoleGuard>
          }
        >
          <Route index element={<JourneysPage />} />
          <Route path="publish" element={<PublishCapacityPage />} />
          <Route path="bookings" element={<BookingsPage />} />
          <Route path="fleet" element={<FleetPage />} />
        </Route>

        <Route
          path="/driver"
          element={
            <RoleGuard allowed={["DRIVER"]}>
              <MobileShell
                roleLabel="Driver"
                onSignOut={signOut}
                tabs={[
                  { to: "/driver", label: "Manifest", icon: ClipboardList },
                  { to: "/driver/scan", label: "Scan QR", icon: QrCode },
                  { to: "/driver/deliver", label: "Deliver", icon: CheckCircle2 },
                ]}
              />
            </RoleGuard>
          }
        >
          <Route
            index
            element={
              <PhasePlaceholder
                title="Assigned Journey Manifest"
                phase="Coming in Phase 5"
                description="Offline-cached loading plan and pickup/drop stops."
              />
            }
          />
          <Route
            path="scan"
            element={
              <PhasePlaceholder
                title="QR Pickup Verification"
                phase="Coming in Phase 5"
                description="Scan booking QR, enter scale weight, and capture loading photos."
              />
            }
          />
          <Route
            path="deliver"
            element={
              <PhasePlaceholder
                title="OTP Proof of Delivery"
                phase="Coming in Phase 5"
                description="Trigger recipient OTP and capture delivery photo."
              />
            }
          />
        </Route>

        <Route
          path="/admin"
          element={
            <RoleGuard allowed={["ADMIN"]}>
              <AdminShell
                onSignOut={signOut}
                items={[
                  { to: "/admin", label: "Queue", icon: CheckCircle2 },
                  { to: "/admin/bookings", label: "Bookings", icon: ClipboardList },
                  { to: "/admin/disputes", label: "Disputes", icon: AlertTriangle },
                  { to: "/admin/stats", label: "Stats", icon: BarChart3 },
                ]}
              />
            </RoleGuard>
          }
        >
          <Route index element={<VerificationQueuePage />} />
          <Route
            path="bookings"
            element={
              <PhasePlaceholder
                title="Booking & Payment Monitor"
                phase="Coming in Phase 4"
                description="Track active holds, webhooks, and escrow ledger entries."
              />
            }
          />
          <Route
            path="disputes"
            element={
              <PhasePlaceholder
                title="Dispute Resolution"
                phase="Coming in Phase 5"
                description="Compare pickup vs. POD photos and authorize refunds."
              />
            }
          />
          <Route
            path="stats"
            element={
              <PhasePlaceholder
                title="Platform Analytics"
                phase="Coming in Phase 6"
                description="Utilization, overbooking=0, and verification SLA metrics."
              />
            }
          />
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
