import { ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TextInputProps,
  View,
  ViewStyle,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useFocusEffect } from 'expo-router';
import { setStatusBarStyle } from 'expo-status-bar';

import { DISPLAY, Icon, PressScale } from '@/components/gym';
import { Palette, THEMES, ThemeId, THEME_IDS, useThemeCtx } from '@/lib/theme';

const cache = new Map<string, ReturnType<typeof makeStyles>>();
function stylesFor(C: Palette) {
  let v = cache.get(C.id);
  if (!v) cache.set(C.id, (v = makeStyles(C)));
  return v;
}

/** Current palette `C`, matching styles `s`, and the theme switcher. */
export function useTheme() {
  const ctx = useThemeCtx();
  return { ...ctx, s: stylesFor(ctx.C) };
}

export function Screen({
  children,
  onRefresh,
  scroll = true,
  edges = ['top'],
  hero,
  overlap,
}: {
  children: ReactNode;
  onRefresh?: () => Promise<unknown>;
  scroll?: boolean;
  edges?: ('top' | 'bottom')[];
  /** Dark gym banner drawn edge to edge above the content (see components/gym Hero). */
  hero?: ReactNode;
  /** Pull the first card up over the hero. */
  overlap?: boolean;
}) {
  const { C, s } = useTheme();
  useFocusEffect(
    useCallback(() => {
      if (!hero) return;
      setStatusBarStyle('light');
      return () => setStatusBarStyle(C.dark ? 'light' : 'dark');
    }, [hero, C.dark]),
  );
  const [refreshing, setRefreshing] = useState(false);
  const refresh = async () => {
    if (!onRefresh) return;
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };
  return (
    <SafeAreaView style={s.screen} edges={hero ? edges.filter((e) => e !== 'top') : edges}>
      {scroll ? (
        <ScrollView
          contentContainerStyle={hero ? { paddingBottom: 48 } : s.content}
          keyboardShouldPersistTaps="handled"
          refreshControl={
            onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={C.brand} colors={[C.brand]} /> : undefined
          }>
          {hero ? (
            <>
              {hero}
              <View style={{ paddingHorizontal: 16, paddingTop: overlap ? 0 : 16, marginTop: overlap ? -46 : 0 }}>{children}</View>
            </>
          ) : (
            children
          )}
        </ScrollView>
      ) : (
        <View style={[s.content, { flex: 1 }]}>{children}</View>
      )}
    </SafeAreaView>
  );
}

export function H1({ children }: { children: ReactNode }) {
  const { s } = useTheme();
  return <Text style={s.h1}>{children}</Text>;
}

export function H2({ children }: { children: ReactNode }) {
  const { s } = useTheme();
  return <Text style={s.h2}>{children}</Text>;
}

export function Muted({ children, style }: { children: ReactNode; style?: object }) {
  const { s } = useTheme();
  return <Text style={[s.muted, style]}>{children}</Text>;
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  const { s } = useTheme();
  return <View style={[s.card, style]}>{children}</View>;
}

export function Row({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  const { s } = useTheme();
  return <View style={[s.row, style]}>{children}</View>;
}

export function Button({
  title,
  onPress,
  kind = 'primary',
  disabled,
  small,
}: {
  title: string;
  onPress: () => unknown;
  kind?: 'primary' | 'secondary' | 'danger' | 'ok';
  disabled?: boolean;
  small?: boolean;
}) {
  const { C, s } = useTheme();
  const [busy, setBusy] = useState(false);
  const bg = { primary: C.brand, secondary: C.card, danger: C.bad, ok: C.ok }[kind];
  const fg = kind === 'secondary' ? C.text : kind === 'primary' ? C.onBrand : C.dark ? C.bg : '#FFF';
  return (
    <PressScale
      accessibilityRole="button"
      disabled={disabled || busy}
      haptic={kind === 'ok' ? 'success' : kind === 'primary' ? 'medium' : 'light'}
      onPress={async () => {
        setBusy(true);
        try {
          await onPress();
        } finally {
          setBusy(false);
        }
      }}
      style={[
        s.btn,
        small && s.btnSmall,
        { backgroundColor: bg, opacity: disabled ? 0.45 : 1 },
        kind === 'secondary' && { borderWidth: 1, borderColor: C.line },
      ]}>
      {busy ? <ActivityIndicator color={fg} /> : <Text style={[s.btnText, small && { fontSize: 18 }, { color: fg }]}>{title}</Text>}
    </PressScale>
  );
}

export function Field({ label, secureTextEntry, ...props }: TextInputProps & { label: string }) {
  const { C, s } = useTheme();
  const [show, setShow] = useState(false);
  return (
    <View style={{ marginBottom: 12 }}>
      <Text style={s.label}>{label}</Text>
      <View style={{ justifyContent: 'center' }}>
        <TextInput
          placeholderTextColor={C.muted}
          style={[s.input, secureTextEntry ? { paddingRight: 52 } : null]}
          secureTextEntry={secureTextEntry && !show}
          autoCapitalize={secureTextEntry ? 'none' : props.autoCapitalize}
          autoCorrect={secureTextEntry ? false : props.autoCorrect}
          {...props}
        />
        {secureTextEntry ? (
          <Pressable
            onPress={() => setShow((v) => !v)}
            accessibilityRole="button"
            accessibilityLabel={show ? 'Hide password' : 'Show password'}
            hitSlop={10}
            style={{ position: 'absolute', right: 6, height: 44, width: 44, alignItems: 'center', justifyContent: 'center' }}>
            <Icon name={show ? 'eye-off-outline' : 'eye-outline'} size={22} color={C.muted} />
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}

export function Chips<T extends string>({
  options,
  value,
  onChange,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  const { C, s } = useTheme();
  return (
    <Row style={{ flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
      {options.map((o) => (
        <Pressable
          key={o.value}
          onPress={() => onChange(o.value)}
          style={[s.chip, value === o.value && { backgroundColor: C.brand, borderColor: C.brand }]}>
          <Text style={{ color: value === o.value ? C.onBrand : C.text, fontWeight: '700' }}>{o.label}</Text>
        </Pressable>
      ))}
    </Row>
  );
}

type Tone = 'ok' | 'warn' | 'bad' | 'info' | 'muted';
const STATUS_TONE: Record<string, Tone> = {
  active: 'ok', booked: 'ok', attended: 'ok', paid: 'ok', sent: 'ok',
  pending_payment: 'warn', waitlist: 'warn', queued: 'warn',
  frozen: 'info',
  expired: 'bad', no_show: 'bad', failed: 'bad',
  cancelled: 'muted', refunded: 'muted',
};

export function toneColors(C: Palette, tone: Tone) {
  if (tone === 'muted') return { fg: C.muted, bg: C.line };
  return { fg: C[tone], bg: C[`${tone}Soft`] };
}

export function Badge({ status, label }: { status: string; label?: string }) {
  const { C, s } = useTheme();
  const { fg, bg } = toneColors(C, STATUS_TONE[status] ?? 'muted');
  return (
    <View style={[s.badge, { backgroundColor: bg }]}>
      <Text style={{ color: fg, fontSize: 12, fontWeight: '800', textTransform: 'capitalize' }}>{label ?? status.replace('_', ' ')}</Text>
    </View>
  );
}

export function Stat({ label, value, tone }: { label: string; value: string | number; tone?: Tone | 'brand' }) {
  const { C, s } = useTheme();
  const accent = tone === 'brand' ? C.brand : tone ? toneColors(C, tone).fg : C.brand;
  return (
    <View style={s.stat}>
      <View style={[s.statBar, { backgroundColor: accent }]} />
      <Text style={s.statValue}>{value}</Text>
      <Text style={[s.muted, { fontSize: 13 }]}>{label}</Text>
    </View>
  );
}

/** Theme picker: each swatch previews the theme's background, card and accent. */
export function ThemePicker({ resetLabel = 'Use gym default' }: { resetLabel?: string }) {
  const { C, s, choice, setChoice } = useTheme();
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {THEME_IDS.map((id: ThemeId) => {
        const t = THEMES[id];
        const on = (choice ?? null) === id || (!choice && C.id === id);
        return (
          <Pressable
            key={id}
            accessibilityRole="button"
            accessibilityLabel={`${t.label} theme`}
            onPress={() => setChoice(id)}
            style={[s.swatch, { borderColor: on ? C.brand : C.line, borderWidth: on ? 2.5 : 1 }]}>
            <View style={{ backgroundColor: t.bg, borderRadius: 10, padding: 6, height: 54, justifyContent: 'flex-end' }}>
              <View style={{ backgroundColor: t.card, borderRadius: 6, height: 22, flexDirection: 'row', alignItems: 'center', paddingHorizontal: 5, gap: 4 }}>
                <View style={{ width: 22, height: 10, borderRadius: 5, backgroundColor: t.brand }} />
                <View style={{ flex: 1, height: 4, borderRadius: 2, backgroundColor: t.line }} />
              </View>
            </View>
            <Text style={{ color: C.text, fontWeight: on ? '800' : '600', marginTop: 6, textAlign: 'center', fontSize: 13 }}>
              {t.label}
              {t.dark ? ' ☾' : ''}
            </Text>
          </Pressable>
        );
      })}
      {choice ? (
        <Pressable onPress={() => setChoice(null)} style={{ paddingVertical: 6 }}>
          <Text style={{ color: C.brand, fontWeight: '700' }}>{resetLabel}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

export function ErrorText({ error }: { error: string | null }) {
  const { s } = useTheme();
  if (!error) return null;
  return <Text style={s.error}>{error}</Text>;
}

export function Empty({ text }: { text: string }) {
  const { s } = useTheme();
  return <Text style={[s.muted, { textAlign: 'center', marginVertical: 24 }]}>{text}</Text>;
}

export function Loading() {
  const { C } = useTheme();
  return <ActivityIndicator style={{ marginVertical: 32 }} color={C.brand} />;
}

/** Load data whenever the screen gets focus (and when `deps` change); returns [data, error, reload]. */
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fnRef = useRef(fn);
  useEffect(() => {
    fnRef.current = fn;
  });
  const key = JSON.stringify(deps);
  const reload = useCallback(async () => {
    try {
      setError(null);
      setData(await fnRef.current());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong');
    }
  }, []);
  useFocusEffect(
    useCallback(() => {
      reload();
    }, [reload]),
  );
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    reload();
  }, [key, reload]);
  return [data, error, reload] as const;
}

function makeStyles(C: Palette) {
  const r = C.radius;
  return StyleSheet.create({
    screen: { flex: 1, backgroundColor: C.bg },
    content: { padding: 16, paddingBottom: 48 },
    h1: { fontFamily: DISPLAY, fontSize: 42, lineHeight: 46, color: C.text, marginBottom: 10, letterSpacing: 0.5 },
    h2: { fontFamily: DISPLAY, fontSize: 24, lineHeight: 28, color: C.text, marginTop: 8, marginBottom: 6, letterSpacing: 0.5 },
    muted: { color: C.muted, fontSize: 14 },
    card: {
      backgroundColor: C.card,
      borderRadius: r,
      padding: 16,
      marginBottom: 12,
      borderWidth: 1,
      borderColor: C.cardBorder,
      shadowColor: '#000',
      shadowOpacity: C.dark ? 0 : 0.06,
      shadowRadius: 12,
      shadowOffset: { width: 0, height: 4 },
      elevation: C.dark ? 0 : 2,
    },
    row: { flexDirection: 'row', alignItems: 'center' },
    btn: { borderRadius: Math.max(10, r - 4), paddingVertical: 13, paddingHorizontal: 16, alignItems: 'center', marginVertical: 4 },
    btnSmall: { paddingVertical: 8, paddingHorizontal: 12 },
    btnText: { fontFamily: DISPLAY, fontSize: 22, lineHeight: 24, letterSpacing: 1.2 },
    label: { color: C.muted, marginBottom: 6, fontSize: 13, fontWeight: '700' },
    input: {
      backgroundColor: C.input,
      borderWidth: 1,
      borderColor: C.line,
      borderRadius: Math.max(10, r - 4),
      padding: 13,
      fontSize: 16,
      color: C.text,
    },
    chip: { borderWidth: 1, borderColor: C.line, borderRadius: 999, paddingVertical: 7, paddingHorizontal: 14, backgroundColor: C.card },
    badge: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, alignSelf: 'flex-start' },
    stat: {
      flexBasis: '47%',
      flexGrow: 1,
      backgroundColor: C.card,
      borderRadius: r,
      padding: 14,
      paddingTop: 16,
      borderWidth: 1,
      borderColor: C.cardBorder,
      overflow: 'hidden',
    },
    statBar: { position: 'absolute', left: 0, top: 0, bottom: 0, width: 4 },
    statValue: { fontFamily: DISPLAY, fontSize: 32, lineHeight: 36, color: C.text },
    error: { color: C.bad, marginVertical: 8, fontWeight: '700' },
    swatch: { width: '31%', padding: 6, borderRadius: 14, backgroundColor: C.card },
  });
}
