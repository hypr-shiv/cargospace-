import { Link, NavLink, Outlet } from "react-router-dom";
import type { LucideIcon } from "lucide-react";
import { LogOut, Truck } from "lucide-react";
import { LanguageSwitcher, useI18n } from "@/shared/lib/i18n";

export interface NavTab {
  to: string;
  label: string;
  icon: LucideIcon;
}

interface MobileShellProps {
  roleLabel: string;
  tabs: NavTab[];
  onSignOut: () => void;
}

export function MobileShell({ roleLabel, tabs, onSignOut }: MobileShellProps) {
  const { t } = useI18n();
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col bg-slate-50 shadow-sm">
      <header className="sticky top-0 z-30 flex h-12 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-900 text-white">
            <Truck className="h-4 w-4" />
          </div>
          <span className="text-sm font-semibold tracking-tight text-slate-900">
            {t("brand")}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <LanguageSwitcher />
          <Link
            to="/login"
            title="Switch section with same account"
            className="rounded-full bg-blue-50 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-blue-700 hover:bg-blue-100"
          >
            {roleLabel} · Switch
          </Link>
          <button
            type="button"
            onClick={onSignOut}
            aria-label={t("signOut")}
            className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </header>

      <main className="flex-1 overflow-y-auto px-4 pb-24 pt-4">
        <Outlet />
      </main>

      <nav
        aria-label="Bottom Navigation"
        className="fixed bottom-0 left-1/2 z-30 flex h-16 w-full max-w-md -translate-x-1/2 items-center justify-around border-t border-slate-200 bg-white/95 px-2 pb-[env(safe-area-inset-bottom)] backdrop-blur"
      >
        {tabs.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end
            className={({ isActive }) =>
              `flex min-h-11 min-w-14 flex-col items-center justify-center gap-0.5 rounded-xl px-2 py-1 text-[11px] font-medium transition-colors ${
                isActive
                  ? "text-blue-600"
                  : "text-slate-500 hover:text-slate-900"
              }`
            }
          >
            <Icon className="h-5 w-5" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
