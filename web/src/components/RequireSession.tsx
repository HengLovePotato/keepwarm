import { Navigate, Outlet, useLocation } from "react-router";

import { ApiError } from "../api/client";
import { useMe } from "../api/hooks";
import { SessionContext } from "../lib/session";
import { ErrorBanner, Loading } from "./ui";

/** Loads the session; signed-out visitors go to the login page and come back afterwards. */
export function RequireSession() {
  const me = useMe();
  const location = useLocation();
  if (me.isPending) return <Loading />;
  if (me.error) {
    if (me.error instanceof ApiError && me.error.status === 401) {
      return <Navigate to="/login" replace state={{ from: location.pathname }} />;
    }
    return (
      <div className="p-6">
        <ErrorBanner error={me.error} />
      </div>
    );
  }
  return (
    <SessionContext.Provider value={me.data}>
      <Outlet />
    </SessionContext.Provider>
  );
}
