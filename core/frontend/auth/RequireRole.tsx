import type { ReactNode } from "react";
import { Outlet } from "react-router";

import type { Permissions, Role } from "../types";
import { useMe } from "./AuthProvider";
import { NoAccess } from "./NoAccess";

interface RequireRoleProps {
  /** Roles that may open the page. Leave out to allow every role. */
  roles?: Role[];
  /** A permission the user must also have. */
  permission?: keyof Permissions;
  /** Shown when allowed. Defaults to the child routes. */
  children?: ReactNode;
}

/** Shows its children only to the given roles; others see a friendly "no access" card. */
export function RequireRole({ roles, permission, children }: RequireRoleProps) {
  const me = useMe();
  if (roles && !roles.includes(me.role)) return <NoAccess />;
  if (permission && !me.permissions[permission]) return <NoAccess />;
  return children ?? <Outlet />;
}
