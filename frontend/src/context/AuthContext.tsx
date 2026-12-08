import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { User } from "../types";
import * as auth from "../services/auth";
import type { DemoInfo } from "../services/auth";

interface AuthContextType {
  user: User | null;
  loading: boolean;
  /** Demo-mode info from the API (accounts offered for one-click sign-in). */
  demo: DemoInfo | null;
  login: (usernameOrEmail: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  /** Sign in as a demo account; reloads into the chat so every page shows that role's view. */
  enterDemo: (username: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

// Set when a visitor signs out, so demo mode doesn't sign them straight back in.
const SIGNED_OUT_KEY = "nexus_signed_out";

const retryable = (err: any) => {
  const status = err?.response?.status;
  return status !== 401 && status !== 403 && status !== 404;
};

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [demo, setDemo] = useState<DemoInfo | null>(null);

  useEffect(() => {
    // If the API is merely unreachable (restarting, offline), keep the tokens and retry
    // shortly; only a rejected session signs the user out.
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const resolveUser = async (): Promise<User | null> => {
      const info = await auth.getDemoInfo().catch((err) => {
        if (retryable(err)) throw err; // API not up yet: wait for it
        return null;
      });
      if (!cancelled) setDemo(info);

      if (localStorage.getItem("access_token")) {
        try {
          return await auth.getMe();
        } catch (err) {
          if (retryable(err)) throw err;
          auth.clearTokens();
        }
      }
      // Demo mode: drop first-time visitors straight into the app, no sign-in screen.
      if (info?.enabled && info.default && !sessionStorage.getItem(SIGNED_OUT_KEY)) {
        await auth.demoLogin(info.default);
        return await auth.getMe();
      }
      return null;
    };

    const start = async () => {
      try {
        const me = await resolveUser();
        if (cancelled) return;
        setUser(me);
        setLoading(false);
      } catch (err) {
        if (cancelled) return;
        if (retryable(err)) {
          timer = setTimeout(start, 2000);
        } else {
          setLoading(false);
        }
      }
    };
    start();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, []);

  const login = useCallback(async (usernameOrEmail: string, password: string) => {
    await auth.login(usernameOrEmail, password);
    sessionStorage.removeItem(SIGNED_OUT_KEY);
    setUser(await auth.getMe());
  }, []);

  const register = useCallback(async (username: string, email: string, password: string) => {
    await auth.register(email, username, password);
    await auth.login(username, password);
    sessionStorage.removeItem(SIGNED_OUT_KEY);
    setUser(await auth.getMe());
  }, []);

  const enterDemo = useCallback(async (username: string) => {
    await auth.demoLogin(username);
    sessionStorage.removeItem(SIGNED_OUT_KEY);
    window.location.assign("/chat");
  }, []);

  const logout = useCallback(() => {
    auth.clearTokens();
    sessionStorage.setItem(SIGNED_OUT_KEY, "1");
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, demo, login, register, enterDemo, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
