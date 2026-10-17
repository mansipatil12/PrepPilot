"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";

import { api, onUnauthorized, type User } from "@/lib/api/client";
import { clearQueryCache } from "@/lib/query-cache";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

type AuthContextValue = {
  status: AuthStatus;
  user: User | null;
  /** Re-fetch the current user, e.g. after login or registration. */
  refresh: () => Promise<User | null>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

// Start the session check as soon as this module loads in the browser rather than after the
// first render, so it overlaps with hydration. Used once, by the first AuthProvider mount.
let initialCheck: ReturnType<typeof fetchMe> | null =
  typeof window === "undefined" || process.env.NODE_ENV === "test" ? null : fetchMe();

function fetchMe() {
  return api.GET("/auth/me");
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");
  const userId = useRef<string | null>(null);

  const accept = useCallback((next: User | null) => {
    // Never show one student's cached data to another.
    if (next?.id !== userId.current) clearQueryCache();
    userId.current = next?.id ?? null;
    setUser(next);
    setStatus(next ? "authenticated" : "unauthenticated");
  }, []);

  const refresh = useCallback(async () => {
    const pending = initialCheck ?? fetchMe();
    initialCheck = null;
    const { data } = await pending;
    accept(data ?? null);
    return data ?? null;
  }, [accept]);

  const logout = useCallback(async () => {
    await api.POST("/auth/logout");
    accept(null);
  }, [accept]);

  useEffect(() => {
    // Initial session check against the backend (the cookie is httpOnly, so JS can't read it).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
  }, [refresh]);

  // An expired or revoked session on any request signs the student out here too.
  useEffect(() => onUnauthorized(() => accept(null)), [accept]);

  const value = useMemo(() => ({ status, user, refresh, logout }), [status, user, refresh, logout]);
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}

/**
 * The session status for data loading. Components rendered without an AuthProvider (unit
 * tests, isolated previews) are treated as signed in.
 */
export function useAuthStatus(): AuthStatus {
  return useContext(AuthContext)?.status ?? "authenticated";
}
