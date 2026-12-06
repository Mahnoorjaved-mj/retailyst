import { NavLink, Outlet } from "react-router";

import { Button } from "@shared/index";

import { APPS } from "../apps";
import { useAuth } from "../auth/AuthProvider";

const ROLE_LABELS = {
  super_admin: "Super Admin",
  store_admin: "Store Admin",
  staff: "Staff",
};

function navClass({ isActive }: { isActive: boolean }) {
  return `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition ${
    isActive
      ? "bg-brand-50 text-brand-700"
      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }`;
}

function NavBadge({ letter }: { letter: string }) {
  return (
    <span
      aria-hidden
      className="flex h-6 w-6 items-center justify-center rounded bg-slate-200 text-xs font-semibold text-slate-700"
    >
      {letter}
    </span>
  );
}

export function AppLayout() {
  const { user, logout } = useAuth();
  const isAdmin = user?.role === "super_admin" || user?.role === "store_admin";

  return (
    <div className="flex min-h-screen">
      <aside className="flex w-60 shrink-0 flex-col border-r border-slate-200 bg-white">
        <NavLink to="/" className="px-5 py-5 text-xl font-bold text-brand-700">
          Retailyst
        </NavLink>
        <nav aria-label="Main" className="flex flex-1 flex-col gap-1 px-3">
          <p className="px-3 pt-2 pb-1 text-xs font-semibold tracking-wide text-slate-400 uppercase">
            Apps
          </p>
          {APPS.map((app) => (
            <NavLink key={app.key} to={app.path} className={navClass}>
              <NavBadge letter={app.name[0]} />
              {app.name}
            </NavLink>
          ))}
          {isAdmin && (
            <>
              <p className="px-3 pt-4 pb-1 text-xs font-semibold tracking-wide text-slate-400 uppercase">
                Platform
              </p>
              <NavLink to="/admin" className={navClass}>
                <NavBadge letter="A" />
                Admin
              </NavLink>
            </>
          )}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-end gap-4 border-b border-slate-200 bg-white px-6">
          {user && (
            <div className="text-right">
              <p className="text-sm font-medium text-slate-900">{user.full_name}</p>
              <p className="text-xs text-slate-500">{ROLE_LABELS[user.role]}</p>
            </div>
          )}
          <Button variant="secondary" onClick={logout}>
            Log out
          </Button>
        </header>
        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
