import React, { createContext, useContext, useEffect, useState } from "react";
import { authService } from "@/services/auth.service";
import type { Pharmacy, TokenResponse, User } from "@/types";

interface AuthContextValue {
  user: User | null;
  pharmacy: Pharmacy | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: Parameters<typeof authService.register>[0]) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [pharmacy, setPharmacy] = useState<Pharmacy | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const loadSession = async () => {
    const token = localStorage.getItem("v1_access_token");
    if (!token) {
      setIsLoading(false);
      return;
    }
    try {
      const me = await authService.me();
      setUser(me);
      if (me.default_pharmacy_id) {
        localStorage.setItem("v1_pharmacy_id", me.default_pharmacy_id);
        const ph = await authService.getCurrentPharmacy().catch(() => null);
        setPharmacy(ph);
      }
    } catch {
      localStorage.removeItem("v1_access_token");
      localStorage.removeItem("v1_refresh_token");
      localStorage.removeItem("v1_pharmacy_id");
      setUser(null);
      setPharmacy(null);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadSession();
  }, []);

  const persistAuth = async (res: TokenResponse) => {
    localStorage.setItem("v1_access_token", res.access_token);
    localStorage.setItem("v1_refresh_token", res.refresh_token);
    if (res.user.default_pharmacy_id) {
      localStorage.setItem("v1_pharmacy_id", res.user.default_pharmacy_id);
    }
    setUser(res.user);
    const ph = await authService.getCurrentPharmacy().catch(() => null);
    setPharmacy(ph);
  };

  const login = async (email: string, password: string) => {
    const res = await authService.login(email, password);
    await persistAuth(res);
  };

  const register = async (payload: Parameters<typeof authService.register>[0]) => {
    const res = await authService.register(payload);
    await persistAuth(res);
  };

  const logout = () => {
    localStorage.removeItem("v1_access_token");
    localStorage.removeItem("v1_refresh_token");
    localStorage.removeItem("v1_pharmacy_id");
    setUser(null);
    setPharmacy(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        pharmacy,
        isLoading,
        login,
        register,
        logout,
        refreshProfile: loadSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
