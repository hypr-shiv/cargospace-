import { lazy, Suspense } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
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
import { useI18n } from "@/shared/lib/i18n";
import type { components } from "@/shared/api/schema";

const AdminSettlementsPage = lazy(() =>
  import("@/features/admin/AdminSettlementsPage").then((m) => ({
    default: m.AdminSettlementsPage,
  }))
);
const DisputesQueuePage = lazy(() =>
  import("@/features/admin/DisputesQueuePage").then((m) => ({
    default: m.DisputesQueuePage,
  }))
);
const VerificationQueuePage = lazy(() =>
  import("@/features/admin/VerificationQueuePage").then((m) => ({
    default: m.VerificationQueuePage,
  }))
);
const DriverDeliverPage = lazy(() =>
  import("@/features/driver/DriverDeliverPage").then((m) => ({
    default: m.DriverDeliverPage,
  }))
);
const DriverManifestPage = lazy(() =>
  import("@/features/driver/DriverManifestPage").then((m) => ({
    default: m.DriverManifestPage,
  }))
);
const DriverScanPage = lazy(() =>
  import("@/features/driver/DriverScanPage").then((m) => ({
    default: m.DriverScanPage,
  }))
);
const FleetPage = lazy(() =>
  import("@/features/provider/FleetPage").then((m) => ({
    default: m.FleetPage,
  }))
);
const JourneysPage = lazy(() =>
  import("@/features/provider/JourneysPage").then((m) => ({
    default: m.JourneysPage,
  }))
);
const PublishCapacityPage = lazy(() =>
  import("@/features/provider/PublishCapacityPage").then((m) => ({
    default: m.PublishCapacityPage,
  }))
);
const BookingsPage = lazy(() =>
  import("@/features/shared/BookingsPage").then((m) => ({
    default: m.BookingsPage,
  }))
);
const CargoCalculatorPage = lazy(() =>
  import("@/features/trader/CargoCalculatorPage").then((m) => ({
    default: m.CargoCalculatorPage,
  }))
);
const SearchCapacityPage = lazy(() =>
  import("@/features/trader/SearchCapacityPage").then((m) => ({
    default: m.SearchCapacityPage,
  }))
);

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

function TraderAccountPanel() {
  const { profile, signOut } = useAuth();
  return (
    <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <h2 className="text-base font-bold text-slate-900">Trader Account</h2>
      <div className="space-y-1 text-xs text-slate-600">
        <p>
          <span className="font-semibold text-slate-800">Name:</span>{" "}
          {profile?.full_name ?? "CargoShare User"}
        </p>
        <p>
          <span className="font-semibold text-slate-800">Contact:</span>{" "}
          {profile?.phone ?? profile?.email ?? "--"}
        </p>
        <p>
          <span className="font-semibold text-slate-800">Active Role:</span>{" "}
          {profile?.role ?? "TRADER"}
        </p>
      </div>
      <div className="grid grid-cols-2 gap-2 pt-1">
        <Link
          to="/login"
          className="flex min-h-11 items-center justify-center rounded-xl border border-slate-300 text-xs font-semibold text-slate-800"
        >
          Switch Role
        </Link>
        <button
          type="button"
          onClick={() => void signOut()}
          className="min-h-11 rounded-xl bg-slate-900 text-xs font-semibold text-white"
        >
          Sign Out
        </button>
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
  const { t } = useI18n();

  return (
    <BrowserRouter>
      <Suspense
        fallback={
          <div className="flex min-h-dvh items-center justify-center text-sm text-slate-500">
            Loading CargoShare...
          </div>
        }
      >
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
                    { to: "/trader", label: t("search"), icon: Search },
                    { to: "/trader/cargo", label: t("cargo"), icon: Box },
                    { to: "/trader/bookings", label: t("bookings"), icon: ClipboardList },
                    { to: "/trader/account", label: t("account"), icon: User },
                  ]}
                />
              </RoleGuard>
            }
          >
          <Route index element={<SearchCapacityPage />} />
          <Route path="cargo" element={<CargoCalculatorPage />} />
          <Route path="bookings" element={<BookingsPage />} />
          <Route path="account" element={<TraderAccountPanel />} />
        </Route>

          <Route
            path="/provider"
            element={
              <RoleGuard allowed={["PROVIDER"]}>
                <MobileShell
                  roleLabel="Provider"
                  onSignOut={signOut}
                  tabs={[
                    { to: "/provider", label: t("journeys"), icon: RouteIcon },
                    { to: "/provider/publish", label: t("publish"), icon: PlusCircle },
                    { to: "/provider/bookings", label: t("bookings"), icon: ClipboardList },
                    { to: "/provider/fleet", label: t("fleet"), icon: Truck },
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
                    { to: "/driver", label: t("manifest"), icon: ClipboardList },
                    { to: "/driver/scan", label: t("scanQr"), icon: QrCode },
                    { to: "/driver/deliver", label: t("deliver"), icon: CheckCircle2 },
                  ]}
                />
              </RoleGuard>
            }
          >
          <Route index element={<DriverManifestPage />} />
          <Route path="scan" element={<DriverScanPage />} />
          <Route path="deliver" element={<DriverDeliverPage />} />
        </Route>

        <Route
          path="/admin"
          element={
            <RoleGuard allowed={["ADMIN"]}>
              <AdminShell
                onSignOut={signOut}
                items={[
                  { to: "/admin", label: "Queue", icon: CheckCircle2 },
                  { to: "/admin/bookings", label: "Settlements", icon: ClipboardList },
                  { to: "/admin/disputes", label: "Disputes", icon: AlertTriangle },
                  { to: "/admin/stats", label: "Stats", icon: BarChart3 },
                ]}
              />
            </RoleGuard>
          }
        >
          <Route index element={<VerificationQueuePage />} />
          <Route path="bookings" element={<AdminSettlementsPage />} />
          <Route path="disputes" element={<DisputesQueuePage />} />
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
      </Suspense>
    </BrowserRouter>
  );
}
