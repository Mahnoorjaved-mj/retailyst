import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { Spinner } from "@shared/index";

import { useAuth } from "./AuthProvider";

/** Shows its children only to logged-in users; others go to /login. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return (
      <div className="flex h-screen items-center justify-center text-brand-600">
        <Spinner size="lg" />
      </div>
    );
  }
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return children;
}
