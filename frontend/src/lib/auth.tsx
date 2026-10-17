"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { api, type User } from "@/lib/api/client";

type AuthStatus = "loading" | "authenticated" | "unauthenticated";

type AuthContextValue = {
  status: AuthStatus;
  user: User | null;
  /** Re-fetch the current user, e.g. after login or registration. */
  refresh: () => Promise<User | null>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  const refresh = useCallback(async () => {
    const { data } = await api.GET("/auth/me");
    setUser(data ?? null);
    setStatus(data ? "authenticated" : "unauthenticated");
    return data ?? null;
  }, []);

  const logout = useCallback(async () => {
    await api.POST("/auth/logout");
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  useEffect(() => {
    // Initial session check against the backend (the cookie is httpOnly, so JS can't read it).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
  }, [refresh]);

  const value = useMemo(() => ({ status, user, refresh, logout }), [status, user, refresh, logout]);
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}
