import { Outlet, useLocation } from "react-router";

import { APPS } from "../apps";
import { useMe } from "./AuthProvider";
import { NoAccess } from "./NoAccess";

/** Wraps the app routes: an app opens only if it is in the user's list of apps. */
export function RequireApp() {
  const me = useMe();
  const { pathname } = useLocation();
  const app = APPS.find((a) => pathname === a.path || pathname.startsWith(`${a.path}/`));
  if (app && !me.apps.includes(app.key)) {
    return (
      <NoAccess reason={`${app.name} is not turned on for you. Ask your Store Admin about it.`} />
    );
  }
  return <Outlet />;
}
