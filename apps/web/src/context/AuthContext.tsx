"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { getToken } from "@/lib/api";
import { fetchMe, login as apiLogin, logout as apiLogout, type CurrentUser } from "@/lib/auth";

type Status = "loading" | "authed" | "anon";

interface AuthState {
  user: CurrentUser | null;
  status: Status;
  login: (email: string, password: string) => Promise<CurrentUser>;
  logout: () => Promise<void>;
}

const AuthCtx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [status, setStatus] = useState<Status>("loading");

  useEffect(() => {
    let active = true;
    if (!getToken()) {
      setStatus("anon");
      return;
    }
    fetchMe()
      .then((u) => active && (setUser(u), setStatus("authed")))
      .catch(() => active && (setUser(null), setStatus("anon")));
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const u = await apiLogin(email, password);
    setUser(u);
    setStatus("authed");
    return u;
  }, []);

  const logout = useCallback(async () => {
    await apiLogout();
    setUser(null);
    setStatus("anon");
  }, []);

  return <AuthCtx.Provider value={{ user, status, login, logout }}>{children}</AuthCtx.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthCtx);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
