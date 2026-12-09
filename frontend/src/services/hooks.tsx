import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, ApiError, setCsrf, setUnauthorizedHandler } from "./api";
import { useLiveEvent } from "./live";
import type { CatalogEntry } from "./types";

export interface ApiState<T> {
  data: T | null;
  error: ApiError | Error | null;
  loading: boolean;
  reload: () => void;
}

/** Load an API path, refresh periodically and when matching live events arrive. */
export function useApi<T>(path: string, options: { refreshMs?: number; events?: string[] } = {}): ApiState<T> {
  const { refreshMs = 30_000, events = [] } = options;
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | Error | null>(null);
  const [loading, setLoading] = useState(true);
  const mounted = useRef(true);
  const pending = useRef<number | undefined>(undefined);
  const lastLoad = useRef(0);

  const load = useCallback(async () => {
    lastLoad.current = Date.now();
    try {
      const result = await api.get<T>(path);
      if (!mounted.current) return;
      setData(result);
      setError(null);
    } catch (err) {
      if (mounted.current) setError(err instanceof Error ? err : new Error(String(err)));
    } finally {
      if (mounted.current) setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    mounted.current = true;
    setLoading(true);
    void load();
    // No polling while the tab is hidden; catch up as soon as it is visible again.
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "hidden") void load();
    }, refreshMs);
    const onVisible = () => {
      if (document.visibilityState === "visible" && Date.now() - lastLoad.current >= refreshMs) void load();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      mounted.current = false;
      window.clearInterval(timer);
      window.clearTimeout(pending.current);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [load, refreshMs]);

  // Debounce bursts of live events into one reload.
  useLiveEvent(events, () => {
    window.clearTimeout(pending.current);
    pending.current = window.setTimeout(() => void load(), 800);
  });

  return { data, error, loading, reload: () => void load() };
}

// ------------------------------------------------------------------------- auth
type AuthStatus = "unknown" | "in" | "out";

interface AuthState {
  status: AuthStatus;
  login: (password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  markLoggedOut: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("unknown");

  const refresh = useCallback(async () => {
    try {
      const me = await api.get<{ csrf: string }>("/api/auth/me");
      setCsrf(me.csrf);
      setStatus("in");
    } catch {
      setStatus("out");
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => setStatus("out"));
    void refresh();
    return () => setUnauthorizedHandler(null);
  }, [refresh]);

  const login = useCallback(async (password: string) => {
    const result = await api.post<{ csrf: string }>("/api/auth/login", { password });
    setCsrf(result.csrf);
    setStatus("in");
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.post("/api/auth/logout");
    } finally {
      setCsrf("");
      setStatus("out");
    }
  }, []);

  return (
    <AuthContext.Provider value={{ status, login, logout, refresh, markLoggedOut: () => setStatus("out") }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

// --------------------------------------------------------------- error catalog
const CatalogContext = createContext<Record<string, CatalogEntry>>({});

export function CatalogProvider({ children }: { children: ReactNode }) {
  const [catalog, setCatalog] = useState<Record<string, CatalogEntry>>({});
  useEffect(() => {
    api
      .get<Record<string, CatalogEntry>>("/api/errors/catalog")
      .then(setCatalog)
      .catch(() => undefined);
  }, []);
  return <CatalogContext.Provider value={catalog}>{children}</CatalogContext.Provider>;
}

export function useCatalog(): Record<string, CatalogEntry> {
  return useContext(CatalogContext);
}
