import { Outlet } from "react-router";

import { Button } from "@shared/index";

import { useAuth } from "../auth/AuthProvider";
import { Sidebar } from "./Sidebar";

const ROLE_LABELS = {
  super_admin: "Super Admin",
  store_admin: "Store Admin",
  staff: "Staff",
};

export function AppLayout() {
  const { user, logout } = useAuth();

  return (
    <div className="flex min-h-screen">
      {user && <Sidebar me={user} />}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white px-6">
          <p className="truncate text-sm font-semibold text-slate-700">{user?.store_name ?? ""}</p>
          <div className="flex items-center gap-4">
            {user && (
              <div className="text-right">
                <p className="text-sm font-medium text-slate-900">{user.full_name}</p>
                <p className="text-xs text-slate-500">{ROLE_LABELS[user.role]}</p>
              </div>
            )}
            <Button variant="secondary" onClick={logout}>
              Log out
            </Button>
          </div>
        </header>
        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
