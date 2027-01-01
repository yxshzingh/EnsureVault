"use client";

import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import { api } from "@/lib/api";

export type Role = "customer" | "admin" | "agent" | "claims_manager";

export interface AuthUser {
  user_id: number;
  name: string;
  email: string;
  role: Role;
  customer_id: number | null;
  agent_id: number | null;
  must_change_password: boolean;
  kyc_status?: "Pending" | "Verified" | "Rejected";
}

interface AuthContextType {
  user: AuthUser | null;
  /** True until we know whether someone is signed in. */
  loading: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

export const HOME: Record<Role, string> = {
  customer: "/customer/dashboard",
  agent: "/agent/dashboard",
  claims_manager: "/manager/dashboard",
  admin: "/admin/dashboard",
};

export const homeFor = (user: AuthUser) => (user.must_change_password ? "/account/password" : HOME[user.role]);

const AuthContext = createContext<AuthContextType>({
  user: null,
  loading: true,
  login: async () => {
    throw new Error("AuthProvider is missing");
  },
  logout: async () => {},
  refresh: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(
    () =>
      api<AuthUser>("/auth/me")
        .then(setUser)
        .catch(() => setUser(null))
        .finally(() => setLoading(false)),
    [],
  );

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = async (email: string, password: string) => {
    const signedIn = await api<AuthUser>("/auth/login", { json: { email, password } });
    setUser(signedIn);
    return signedIn;
  };

  const logout = async () => {
    await api("/auth/logout", { method: "POST" });
    setUser(null);
  };

  return <AuthContext.Provider value={{ user, loading, login, logout, refresh }}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
