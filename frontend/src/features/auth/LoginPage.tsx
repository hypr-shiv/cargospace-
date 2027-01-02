import { useState } from "react";
import { useNavigate } from "react-router-dom";
import type { ConfirmationResult } from "firebase/auth";
import { Package, Phone, ShieldAlert, ShieldCheck, Truck, UserCheck } from "lucide-react";
import { Drawer } from "vaul";
import { useAuth } from "./AuthContext";
import {
  isFirebaseConfigured,
  sendPhoneOtp,
  signInWithGoogle,
} from "@/shared/lib/firebase";
import { LanguageSwitcher, useI18n } from "@/shared/lib/i18n";
import type { components } from "@/shared/api/schema";

type RoleOption = components["schemas"]["UserRole"];

const ROLE_CARDS: {
  role: RoleOption;
  title: string;
  subtitle: string;
  icon: typeof Package;
}[] = [
  {
    role: "TRADER",
    title: "Trader / Exporter",
    subtitle: "Book shared truck capacity & track cargo",
    icon: Package,
  },
  {
    role: "PROVIDER",
    title: "Logistics Provider",
    subtitle: "Publish unused Pan-India truck space",
    icon: Truck,
  },
  {
    role: "DRIVER",
    title: "Driver / Loader",
    subtitle: "QR pickup verify, milestones & OTP POD",
    icon: UserCheck,
  },
  {
    role: "ADMIN",
    title: "Admin / Operations",
    subtitle: "Approve provider KYC, disputes & T+1 payouts",
    icon: ShieldCheck,
  },
];

function roleHome(role: components["schemas"]["UserRole"]): string {
  switch (role) {
    case "PROVIDER":
      return "/provider";
    case "DRIVER":
      return "/driver";
    case "ADMIN":
      return "/admin";
    default:
      return "/trader";
  }
}

export function LoginPage() {
  const navigate = useNavigate();
  const { firebaseUser, profile, syncWithBackend, signOut } = useAuth();
  const { t } = useI18n();

  const [selectedRole, setSelectedRole] = useState<RoleOption>(
    profile?.role ?? "TRADER"
  );
  const [phoneDigits, setPhoneDigits] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [fullName, setFullName] = useState("");
  const [confirmation, setConfirmation] = useState<ConfirmationResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [roleMismatch, setRoleMismatch] = useState<components["schemas"]["UserRole"] | null>(
    null
  );

  const selectedRoleLabel =
    ROLE_CARDS.find((card) => card.role === selectedRole)?.title ?? selectedRole;

  async function handleSendOtp(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    const cleaned = phoneDigits.replace(/\D/g, "");
    if (cleaned.length !== 10) {
      setErrorMsg("Enter a valid 10-digit Indian mobile number");
      return;
    }
    setBusy(true);
    try {
      const result = await sendPhoneOtp(`+91${cleaned}`, "recaptcha-container");
      setConfirmation(result);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to send OTP");
    } finally {
      setBusy(false);
    }
  }

  async function runLoginFlow(action: () => Promise<void>, fallbackError: string) {
    setErrorMsg(null);
    setRoleMismatch(null);
    setBusy(true);
    try {
      await action();
      const user = await syncWithBackend(selectedRole, fullName || undefined, true);
      if (user.role !== selectedRole) {
        setRoleMismatch(user.role);
        return;
      }
      navigate(roleHome(user.role), { replace: true });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : fallbackError);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyOtp(e: React.FormEvent) {
    e.preventDefault();
    if (!confirmation) return;
    await runLoginFlow(async () => {
      await confirmation.confirm(otpCode.trim());
    }, "Invalid OTP");
  }

  async function handleGoogleLogin() {
    await runLoginFlow(async () => {
      await signInWithGoogle();
    }, "Google sign-in failed");
  }

  async function handleQuickContinue() {
    await runLoginFlow(async () => {}, "Failed to switch role");
  }

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col justify-between bg-slate-50 px-5 py-8">
      <div>
        <div className="mb-6 flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-slate-900 text-white shadow-sm">
              <Truck className="h-6 w-6" />
            </div>
            <div className="min-w-0">
              <h1 className="text-xl font-bold tracking-tight text-slate-900">
                {t("brand")}
              </h1>
              <p className="text-xs text-slate-500">{t("subtitle")}</p>
            </div>
          </div>
          <div className="shrink-0">
            <LanguageSwitcher />
          </div>
        </div>

        {!isFirebaseConfigured && (
          <div className="mb-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              Add your Firebase config to <code>frontend/.env</code> to enable live
              +91 Phone OTP & Google Sign-In.
            </span>
          </div>
        )}

        <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
          {t("signingInAs")}
        </p>
        <div className="mb-5 grid grid-cols-1 gap-2">
          {ROLE_CARDS.map(({ role, title, subtitle, icon: Icon }) => {
            const active = selectedRole === role;
            return (
              <button
                key={role}
                type="button"
                onClick={() => setSelectedRole(role)}
                className={`flex min-h-14 items-center gap-3 rounded-2xl border p-3 text-left transition-all ${
                  active
                    ? "border-blue-600 bg-blue-50/70 ring-1 ring-blue-600"
                    : "border-slate-200 bg-white hover:border-slate-300"
                }`}
              >
                <div
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                    active ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-600"
                  }`}
                >
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <div className="text-sm font-semibold text-slate-900">{title}</div>
                  <div className="text-xs text-slate-500">{subtitle}</div>
                </div>
              </button>
            );
          })}
        </div>

        {firebaseUser && (
          <div className="mb-4 space-y-2.5 rounded-2xl border border-blue-200 bg-blue-50/70 p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-blue-700">
                  Signed in account
                </p>
                <p className="truncate text-sm font-semibold text-slate-900">
                  {firebaseUser.email ?? firebaseUser.phoneNumber}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void signOut()}
                disabled={busy}
                className="shrink-0 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Sign out
              </button>
            </div>
            <button
              type="button"
              onClick={handleQuickContinue}
              disabled={busy}
              className="flex min-h-11 w-full items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {busy ? "Switching section..." : `Open ${selectedRoleLabel}`}
            </button>
          </div>
        )}

        {!confirmation ? (
          <form onSubmit={handleSendOtp} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Name / Business Name (for new accounts)
              </label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Sharma Agro Exports"
                className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm focus:border-blue-600 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Mobile Number
              </label>
              <div className="flex h-11 items-center rounded-xl border border-slate-300 px-3 focus-within:border-blue-600">
                <span className="mr-2 text-sm font-semibold text-slate-500">+91</span>
                <input
                  type="tel"
                  inputMode="numeric"
                  maxLength={10}
                  value={phoneDigits}
                  onChange={(e) => setPhoneDigits(e.target.value)}
                  placeholder="9876543210"
                  className="w-full text-sm focus:outline-none"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Phone className="h-4 w-4" />
              <span>{busy ? "Sending OTP..." : "Continue with Phone OTP"}</span>
            </button>

            <button
              type="button"
              onClick={handleGoogleLogin}
              disabled={busy}
              className="flex min-h-11 w-full items-center justify-center rounded-xl border border-slate-300 bg-white px-4 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50"
            >
              Continue with Google ({selectedRoleLabel})
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-600">
              Enter the 6-digit OTP sent to <strong>+91 {phoneDigits}</strong>
            </p>
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value)}
              placeholder="123456"
              className="h-12 w-full rounded-xl border border-slate-300 px-3 text-center text-lg font-semibold tracking-widest focus:border-blue-600 focus:outline-none"
            />
            <button
              type="submit"
              disabled={busy}
              className="min-h-11 w-full rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {busy ? "Verifying..." : "Verify & Sign In"}
            </button>
            <button
              type="button"
              onClick={() => setConfirmation(null)}
              className="min-h-11 w-full text-xs font-medium text-slate-500"
            >
              Change phone number
            </button>
          </form>
        )}

        {errorMsg && (
          <p className="mt-3 rounded-xl bg-red-50 p-3 text-xs font-medium text-red-700">
            {errorMsg}
          </p>
        )}

        {roleMismatch && (
          <div className="mt-3 space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
            <p className="font-medium">
              This account is locked as <strong>{roleMismatch}</strong> and cannot
              switch into <strong>{selectedRole}</strong> via self-login.
            </p>
            <button
              type="button"
              onClick={() => navigate(roleHome(roleMismatch), { replace: true })}
              className="min-h-10 w-full rounded-lg bg-amber-900 px-3 text-xs font-semibold text-white"
            >
              Continue as {roleMismatch}
            </button>
          </div>
        )}

        <div id="recaptcha-container" />
      </div>

      <Drawer.Root>
        <Drawer.Trigger asChild>
          <button
            type="button"
            className="mt-6 min-h-11 text-center text-xs font-medium text-slate-500 underline-offset-4 hover:underline"
          >
            How CargoShare mobile role verification works
          </button>
        </Drawer.Trigger>
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-md rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-4 h-1.5 w-12 rounded-full bg-slate-300" />
            <Drawer.Title className="text-base font-semibold text-slate-900">
              Role & Verification Model
            </Drawer.Title>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              Traders can search and book immediately after Phone OTP sign-in.
              Logistics Providers complete KYC & vehicle RC/Permit checks before
              publishing capacity. Drivers access only assigned journey manifests
              for QR pickup and OTP POD.
            </p>
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
    </div>
  );
}
