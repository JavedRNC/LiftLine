// App themes. The gym owner picks a default for everyone (Settings → Branding → theme);
// each person can override it on their own phone (Profile → Theme). Stored on the device only.
import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { Platform } from 'react-native';

import { storage } from '@/lib/storage';

export type ThemeId = 'blaze' | 'midnight' | 'iron' | 'royal' | 'ocean' | 'forest' | 'rose';

export interface Palette {
  id: ThemeId;
  label: string;
  dark: boolean;
  bg: string;
  card: string;
  cardBorder: string;
  text: string;
  muted: string;
  line: string;
  input: string;
  brand: string;
  brandDark: string;
  brandSoft: string;
  onBrand: string;
  ok: string;
  okSoft: string;
  warn: string;
  warnSoft: string;
  bad: string;
  badSoft: string;
  info: string;
  infoSoft: string;
  radius: number;
  /** Gym-floor hero gradient (always dark, so white headline text works in every theme). */
  hero: [string, string];
}

const status = {
  light: {
    ok: '#16A34A', okSoft: '#DCFCE7', warn: '#D97706', warnSoft: '#FEF3C7',
    bad: '#DC2626', badSoft: '#FEE2E2', info: '#2563EB', infoSoft: '#DBEAFE',
  },
  dark: {
    ok: '#4ADE80', okSoft: '#12301F', warn: '#FBBF24', warnSoft: '#33270C',
    bad: '#F87171', badSoft: '#3A1717', info: '#60A5FA', infoSoft: '#132743',
  },
};

export const THEMES: Record<ThemeId, Palette> = {
  blaze: {
    id: 'blaze', label: 'Blaze', dark: false, ...status.light,
    bg: '#F6F7FB', card: '#FFFFFF', cardBorder: '#EEF0F5', text: '#111827', muted: '#6B7280', line: '#E5E7EB',
    input: '#FFFFFF', brand: '#EA580C', brandDark: '#C2410C', brandSoft: '#FFEDE0', onBrand: '#FFFFFF', radius: 16, hero: ['#120A06', '#4A1A04'],
  },
  midnight: {
    id: 'midnight', label: 'Midnight', dark: true, ...status.dark,
    bg: '#0A0D12', card: '#141922', cardBorder: '#1F2733', text: '#F3F4F6', muted: '#9AA4B2', line: '#283040',
    input: '#0F141B', brand: '#A3E635', brandDark: '#84CC16', brandSoft: '#1D2A10', onBrand: '#0A0D12', radius: 18, hero: ['#05070A', '#1B2A0C'],
  },
  iron: {
    id: 'iron', label: 'Iron', dark: true, ...status.dark,
    bg: '#0E0E10', card: '#18181B', cardBorder: '#27272A', text: '#FAFAFA', muted: '#A1A1AA', line: '#303036',
    input: '#121214', brand: '#EF4444', brandDark: '#DC2626', brandSoft: '#2C1313', onBrand: '#FFFFFF', radius: 10, hero: ['#050505', '#3A0B0B'],
  },
  royal: {
    id: 'royal', label: 'Royal', dark: true, ...status.dark,
    bg: '#0F0B1A', card: '#1A1429', cardBorder: '#2A2140', text: '#F5F3FF', muted: '#A9A0C6', line: '#30274A',
    input: '#130E21', brand: '#A78BFA', brandDark: '#8B5CF6', brandSoft: '#261D40', onBrand: '#0F0B1A', radius: 18, hero: ['#07050D', '#2A1756'],
  },
  ocean: {
    id: 'ocean', label: 'Ocean', dark: false, ...status.light,
    bg: '#EFF6FA', card: '#FFFFFF', cardBorder: '#E1ECF3', text: '#0F2533', muted: '#5B7083', line: '#D8E4EC',
    input: '#FFFFFF', brand: '#0284C7', brandDark: '#0369A1', brandSoft: '#E0F2FE', onBrand: '#FFFFFF', radius: 14, hero: ['#04121D', '#08395A'],
  },
  forest: {
    id: 'forest', label: 'Forest', dark: false, ...status.light, ok: '#0D9488', okSoft: '#CCFBF1',
    bg: '#F2F6F3', card: '#FFFFFF', cardBorder: '#E2EBE5', text: '#13241A', muted: '#5E7266', line: '#D9E4DD',
    input: '#FFFFFF', brand: '#15803D', brandDark: '#166534', brandSoft: '#DCFCE7', onBrand: '#FFFFFF', radius: 14, hero: ['#05120A', '#0F3D21'],
  },
  rose: {
    id: 'rose', label: 'Rose', dark: false, ...status.light, bad: '#B91C1C',
    bg: '#FBF5F7', card: '#FFFFFF', cardBorder: '#F3E3EA', text: '#2A1520', muted: '#7A6470', line: '#EEDDE5',
    input: '#FFFFFF', brand: '#E11D48', brandDark: '#BE123C', brandSoft: '#FFE4EA', onBrand: '#FFFFFF', radius: 20, hero: ['#14060B', '#4F0C22'],
  },
};

export const THEME_IDS = Object.keys(THEMES) as ThemeId[];
export const isThemeId = (v: unknown): v is ThemeId => typeof v === 'string' && v in THEMES;

const KEY = 'theme';
// Theme isn't secret: on web keep it in localStorage so a reload doesn't lose it.
const prefs = {
  async get() {
    if (Platform.OS === 'web') {
      try {
        return globalThis.localStorage?.getItem(KEY) ?? null;
      } catch {
        return null;
      }
    }
    return storage.get(KEY);
  },
  async set(v: string | null) {
    if (Platform.OS === 'web') {
      try {
        if (v) globalThis.localStorage?.setItem(KEY, v);
        else globalThis.localStorage?.removeItem(KEY);
      } catch {}
      return;
    }
    if (v) await storage.set(KEY, v);
    else await storage.remove(KEY);
  },
};

interface ThemeCtx {
  C: Palette;
  /** The person's own pick, or null when following the gym's default. */
  choice: ThemeId | null;
  setChoice: (id: ThemeId | null) => void;
  setGymDefault: (id: string | null | undefined) => void;
}

const Ctx = createContext<ThemeCtx | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [choice, setChoiceState] = useState<ThemeId | null>(null);
  const [gymDefault, setGymDefaultState] = useState<ThemeId | null>(null);
  useEffect(() => {
    prefs.get().then((v) => {
      if (isThemeId(v)) setChoiceState(v);
    });
  }, []);
  const setChoice = useCallback((id: ThemeId | null) => {
    setChoiceState(id);
    prefs.set(id);
  }, []);
  const setGymDefault = useCallback((id: string | null | undefined) => {
    setGymDefaultState(isThemeId(id) ? id : null);
  }, []);
  const value = useMemo(
    () => ({ C: THEMES[choice ?? gymDefault ?? 'blaze'], choice, setChoice, setGymDefault }),
    [choice, gymDefault, setChoice, setGymDefault],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useThemeCtx() {
  const v = useContext(Ctx);
  if (!v) throw new Error('ThemeProvider missing');
  return v;
}
