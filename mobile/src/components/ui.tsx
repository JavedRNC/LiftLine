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

export const C = {
  bg: '#F4F5F7',
  card: '#FFFFFF',
  text: '#1D2433',
  muted: '#6B7280',
  line: '#E5E7EB',
  brand: '#E8590C',
  brandDark: '#C2410C',
  ok: '#16A34A',
  warn: '#D97706',
  bad: '#DC2626',
  info: '#2563EB',
};

export function Screen({
  children,
  onRefresh,
  scroll = true,
  edges = ['top'],
}: {
  children: ReactNode;
  onRefresh?: () => Promise<unknown>;
  scroll?: boolean;
  edges?: ('top' | 'bottom')[];
}) {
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
    <SafeAreaView style={s.screen} edges={edges}>
      {scroll ? (
        <ScrollView
          contentContainerStyle={s.content}
          keyboardShouldPersistTaps="handled"
          refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={refresh} /> : undefined}>
          {children}
        </ScrollView>
      ) : (
        <View style={[s.content, { flex: 1 }]}>{children}</View>
      )}
    </SafeAreaView>
  );
}

export function H1({ children }: { children: ReactNode }) {
  return <Text style={s.h1}>{children}</Text>;
}

export function H2({ children }: { children: ReactNode }) {
  return <Text style={s.h2}>{children}</Text>;
}

export function Muted({ children, style }: { children: ReactNode; style?: object }) {
  return <Text style={[s.muted, style]}>{children}</Text>;
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return <View style={[s.card, style]}>{children}</View>;
}

export function Row({ children, style }: { children: ReactNode; style?: ViewStyle }) {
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
  const [busy, setBusy] = useState(false);
  const bg = { primary: C.brand, secondary: '#FFF', danger: C.bad, ok: C.ok }[kind];
  const fg = kind === 'secondary' ? C.text : '#FFF';
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled || busy}
      onPress={async () => {
        setBusy(true);
        try {
          await onPress();
        } finally {
          setBusy(false);
        }
      }}
      style={({ pressed }) => [
        s.btn,
        small && s.btnSmall,
        { backgroundColor: bg, opacity: disabled ? 0.5 : pressed ? 0.85 : 1 },
        kind === 'secondary' && { borderWidth: 1, borderColor: C.line },
      ]}>
      {busy ? <ActivityIndicator color={fg} /> : <Text style={[s.btnText, { color: fg }]}>{title}</Text>}
    </Pressable>
  );
}

export function Field({ label, ...props }: TextInputProps & { label: string }) {
  return (
    <View style={{ marginBottom: 12 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput placeholderTextColor={C.muted} style={s.input} {...props} />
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
  return (
    <Row style={{ flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
      {options.map((o) => (
        <Pressable
          key={o.value}
          onPress={() => onChange(o.value)}
          style={[s.chip, value === o.value && { backgroundColor: C.brand, borderColor: C.brand }]}>
          <Text style={{ color: value === o.value ? '#FFF' : C.text, fontWeight: '600' }}>{o.label}</Text>
        </Pressable>
      ))}
    </Row>
  );
}

const STATUS_COLORS: Record<string, string> = {
  active: C.ok,
  booked: C.ok,
  attended: C.ok,
  paid: C.ok,
  sent: C.ok,
  pending_payment: C.warn,
  waitlist: C.warn,
  queued: C.warn,
  frozen: C.info,
  expired: C.bad,
  cancelled: C.muted,
  no_show: C.bad,
  failed: C.bad,
  refunded: C.muted,
};

export function Badge({ status, label }: { status: string; label?: string }) {
  const color = STATUS_COLORS[status] ?? C.muted;
  return (
    <View style={[s.badge, { borderColor: color }]}>
      <Text style={{ color, fontSize: 12, fontWeight: '700' }}>{label ?? status.replace('_', ' ')}</Text>
    </View>
  );
}

export function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <View style={s.stat}>
      <Text style={s.statValue}>{value}</Text>
      <Text style={s.muted}>{label}</Text>
    </View>
  );
}

export function ErrorText({ error }: { error: string | null }) {
  if (!error) return null;
  return <Text style={s.error}>{error}</Text>;
}

export function Empty({ text }: { text: string }) {
  return <Text style={[s.muted, { textAlign: 'center', marginVertical: 24 }]}>{text}</Text>;
}

export function Loading() {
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

export const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg },
  content: { padding: 16, paddingBottom: 48 },
  h1: { fontSize: 24, fontWeight: '800', color: C.text, marginBottom: 12 },
  h2: { fontSize: 17, fontWeight: '700', color: C.text, marginVertical: 8 },
  muted: { color: C.muted, fontSize: 14 },
  card: {
    backgroundColor: C.card,
    borderRadius: 14,
    padding: 16,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
    elevation: 1,
  },
  row: { flexDirection: 'row', alignItems: 'center' },
  btn: { borderRadius: 10, paddingVertical: 14, paddingHorizontal: 16, alignItems: 'center', marginVertical: 4 },
  btnSmall: { paddingVertical: 8, paddingHorizontal: 12 },
  btnText: { fontSize: 16, fontWeight: '700' },
  label: { color: C.muted, marginBottom: 4, fontSize: 13, fontWeight: '600' },
  input: {
    backgroundColor: '#FFF',
    borderWidth: 1,
    borderColor: C.line,
    borderRadius: 10,
    padding: 12,
    fontSize: 16,
    color: C.text,
  },
  chip: { borderWidth: 1, borderColor: C.line, borderRadius: 20, paddingVertical: 6, paddingHorizontal: 12, backgroundColor: '#FFF' },
  badge: { borderWidth: 1.5, borderRadius: 8, paddingHorizontal: 8, paddingVertical: 2, alignSelf: 'flex-start' },
  stat: { flexBasis: '47%', flexGrow: 1, backgroundColor: C.card, borderRadius: 14, padding: 14 },
  statValue: { fontSize: 22, fontWeight: '800', color: C.text },
  error: { color: C.bad, marginVertical: 8, fontWeight: '600' },
});
