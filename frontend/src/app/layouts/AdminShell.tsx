import { Link, NavLink, Outlet } from "react-router-dom";
import type { LucideIcon } from "lucide-react";
import { LogOut, ShieldCheck } from "lucide-react";

export interface AdminNavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

interface AdminShellProps {
  items: AdminNavItem[];
  onSignOut: () => void;
}

export function AdminShell({ items, onSignOut }: AdminShellProps) {
  return (
    <div className="flex min-h-dvh w-full bg-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden w-60 flex-col border-r border-slate-200 bg-white lg:flex">
        <div className="flex h-14 items-center gap-2 border-b border-slate-200 px-5">
          <ShieldCheck className="h-5 w-5 text-blue-600" />
          <span className="font-semibold text-slate-900">CargoShare Admin</span>
        </div>
        <nav className="flex flex-1 flex-col gap-1 p-3">
          {items.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end
              className={({ isActive }) =>
                `flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium ${
                  isActive
                    ? "bg-blue-50 text-blue-700"
                    : "text-slate-600 hover:bg-slate-100"
                }`
              }
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="space-y-1 border-t border-slate-200 p-3">
          <Link
            to="/login"
            className="flex min-h-11 w-full items-center justify-center rounded-lg border border-blue-200 bg-blue-50 px-3 text-xs font-semibold text-blue-700 hover:bg-blue-100"
          >
            Switch Section
          </Link>
          <button
            type="button"
            onClick={onSignOut}
            className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium text-slate-600 hover:bg-slate-100"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Main content (mobile-first centered on small screens, full width on lg:) */}
      <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col bg-slate-50 lg:max-w-none lg:flex-1">
        <header className="sticky top-0 z-30 flex h-12 items-center justify-between border-b border-slate-200 bg-white px-4 lg:hidden">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-blue-600" />
            <span className="text-sm font-semibold">Admin</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Link
              to="/login"
              className="rounded-full bg-blue-50 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-blue-700 hover:bg-blue-100"
            >
              Switch
            </Link>
            <button
              type="button"
              onClick={onSignOut}
              aria-label="Sign out"
              className="flex min-h-11 min-w-11 items-center justify-center text-slate-500"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 pb-24 lg:p-6 lg:pb-6">
          <Outlet />
        </main>

        <nav className="fixed bottom-0 left-1/2 z-30 flex h-16 w-full max-w-md -translate-x-1/2 items-center justify-around border-t border-slate-200 bg-white px-2 lg:hidden">
          {items.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end
              className={({ isActive }) =>
                `flex min-h-11 min-w-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium ${
                  isActive ? "text-blue-600" : "text-slate-500"
                }`
              }
            >
              <Icon className="h-5 w-5" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  );
}
