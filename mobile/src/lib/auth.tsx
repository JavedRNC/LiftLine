import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { api, setToken, setUnauthorizedHandler } from './api';
import { storage } from './storage';
import type { Gym, Me, TokenOut } from './types';

interface AuthState {
  ready: boolean;
  me: Me | null;
  gym: Gym | null;
  gymCode: string;
  can: (perm: string) => boolean;
  login: (gymCode: string, loginId: string, password: string) => Promise<void>;
  changePassword: (current: string, next: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [gym, setGym] = useState<Gym | null>(null);
  const [gymCode, setGymCode] = useState('');

  const clear = useCallback(async () => {
    setToken(null);
    setMe(null);
    setGym(null);
    await storage.remove('token');
  }, []);

  const loadProfile = useCallback(async () => {
    const m = await api.get<Me>('/auth/me');
    setMe(m);
    if (m.gym_id && !m.must_change_password) {
      try {
        setGym(await api.get<Gym>('/gym'));
      } catch {
        setGym(null);
      }
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clear();
    });
    (async () => {
      setGymCode((await storage.get('gymCode')) ?? '');
      const saved = await storage.get('token');
      if (saved) {
        setToken(saved);
        try {
          await loadProfile();
        } catch {
          await clear();
        }
      }
      setReady(true);
    })();
    return () => setUnauthorizedHandler(null);
  }, [clear, loadProfile]);

  const applyToken = useCallback(
    async (out: TokenOut) => {
      setToken(out.access_token);
      await storage.set('token', out.access_token);
      await loadProfile();
    },
    [loadProfile],
  );

  const login = useCallback(
    async (code: string, loginId: string, password: string) => {
      const c = code.trim().toLowerCase();
      const out = await api.post<TokenOut>('/auth/login', {
        gym_code: c || undefined,
        login_id: loginId.trim(),
        password,
      });
      setGymCode(c);
      await storage.set('gymCode', c);
      await applyToken(out);
    },
    [applyToken],
  );

  const changePassword = useCallback(
    async (current: string, next: string) => {
      const out = await api.post<TokenOut>('/auth/password', {
        current_password: current,
        new_password: next,
      });
      await applyToken(out);
    },
    [applyToken],
  );

  const value = useMemo<AuthState>(
    () => ({
      ready,
      me,
      gym,
      gymCode,
      can: (perm) => !!me?.permissions.includes(perm),
      login,
      changePassword,
      logout: clear,
      refresh: loadProfile,
    }),
    [ready, me, gym, gymCode, login, changePassword, clear, loadProfile],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error('useAuth outside AuthProvider');
  return v;
}

/** Which tab group a user lands in. */
export function homeFor(me: Me): '/home' | '/dashboard' | '/trainees' {
  if (me.role === 'member') return '/home';
  if (me.role === 'trainer') return '/trainees';
  return '/dashboard';
}
