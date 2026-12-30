import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { useApi } from "./api/context";

interface AuthValue {
  token: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

/** The token lives in memory only (not localStorage), so XSS cannot read it from storage. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const api = useApi();
  const [token, setToken] = useState<string | null>(null);
  const signIn = useCallback(
    async (email: string, password: string) => {
      const result = await api.login(email, password);
      setToken(result.token);
    },
    [api],
  );
  const value = useMemo(() => ({ token, signIn, signOut: () => setToken(null) }), [token, signIn]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function RequireAuth() {
  const { token } = useAuth();
  return token ? <Outlet /> : <Navigate to="/login" replace />;
}
