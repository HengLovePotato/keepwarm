import { createContext, useContext } from "react";

import type { Me } from "../api/types";

export const SessionContext = createContext<Me | null>(null);

/** The signed-in user, their workspace and the workspace's "today". Only inside the app shell. */
export function useSession(): Me {
  const me = useContext(SessionContext);
  if (!me) throw new Error("useSession must be used inside the signed-in app");
  return me;
}

export function isAdmin(me: Me): boolean {
  return me.user.role === "owner" || me.user.role === "admin";
}
