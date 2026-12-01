"use client";
import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { useRouter } from "next/navigation";

import { api, getToken, setToken } from "./api";
import type { GymSettings, Me, TokenOut } from "./types";

interface Auth {
  ready: boolean;
  me: Me | null;
  gym: GymSettings | null;
  can: (perm: string) => boolean;
  hasModule: (m: string) => boolean;
  login: (gymCode: string, loginId: string, password: string, remember: boolean) => Promise<Me>;
  changePassword: (current: string, next: string) => Promise<void>;
  logout: () => void;
  reloadGym: () => Promise<void>;
}

const Ctx = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [gym, setGym] = useState<GymSettings | null>(null);
  const router = useRouter();

  useEffect(() => {
    // Session expired / revoked (any 401): drop local state and go to login.
    const onLogout = () => {
      setMe(null);
      setGym(null);
      router.replace("/login/");
    };
    window.addEventListener("liftline:logout", onLogout);
    return () => window.removeEventListener("liftline:logout", onLogout);
  }, [router]);

  const loadGym = useCallback(async (m: Me) => {
    if (m.gym_id && !m.must_change_password) setGym(await api.get<GymSettings>("/gym"));
    else setGym(null);
  }, []);

  const load = useCallback(async () => {
    const m = await api.get<Me>("/auth/me");
    setMe(m);
    await loadGym(m);
    return m;
  }, [loadGym]);

  useEffect(() => {
    (async () => {
      if (getToken()) {
        try {
          await load();
        } catch {
          setToken(null);
        }
      }
      setReady(true);
    })();
  }, [load]);

  const login = useCallback(
    async (gymCode: string, loginId: string, password: string, remember: boolean) => {
      const out = await api.post<TokenOut>("/auth/login", {
        gym_code: gymCode.trim().toLowerCase() || undefined,
        login_id: loginId.trim(),
        password,
      });
      setToken(out.access_token, remember);
      localStorage.setItem("liftline.gym", gymCode.trim().toLowerCase());
      return load();
    },
    [load],
  );

  const changePassword = useCallback(
    async (current: string, next: string) => {
      const remember = !!localStorage.getItem("liftline.token");
      const out = await api.post<TokenOut>("/auth/password", { current_password: current, new_password: next });
      setToken(out.access_token, remember);
      await load();
    },
    [load],
  );

  const value = useMemo<Auth>(
    () => ({
      ready,
      me,
      gym,
      can: (p) => !!me?.permissions.includes(p),
      hasModule: (m) => !!gym?.modules.includes(m),
      login,
      changePassword,
      logout: () => {
        setToken(null);
        window.dispatchEvent(new Event("liftline:logout"));
      },
      reloadGym: async () => {
        if (me) await loadGym(me);
      },
    }),
    [ready, me, gym, login, changePassword, loadGym],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth outside AuthProvider");
  return v;
}
