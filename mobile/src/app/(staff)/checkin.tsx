import { CameraView, useCameraPermissions } from 'expo-camera';
import { useEffect, useRef, useState } from 'react';
import { Animated, Platform, Text, TextInput, View } from 'react-native';

import { Celebrate, DISPLAY, Hero, Icon, PressScale, Section } from '@/components/gym';

import { Button, Card, ErrorText, Muted, Row, Screen, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { Member, Page, Stats } from '@/lib/types';

type Result = { ok: boolean; text: string; sub?: string };

export default function CheckInScreen() {
  const { C, s } = useTheme();
  const { t } = useI18n();
  const [perm, requestPerm] = useCameraPermissions();
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [q, setQ] = useState('');
  const [found, setFound] = useState<Member[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const busy = useRef(false);

  // Greets the member by name with their streak (best effort: the check-in already succeeded).
  const welcome = async (memberId: number, name?: string) => {
    let who = name;
    let sub: string | undefined;
    try {
      const [m, st] = await Promise.all([
        name ? Promise.resolve({ name }) : api.get<{ name: string }>(`/members/${memberId}`),
        api.get<Stats>(`/members/${memberId}/stats`),
      ]);
      who = m.name;
      sub = st.current_streak > 1 ? `🔥 ${st.current_streak} ${t('streak')}` : `${st.total_visits} ${t('visits').toLowerCase()}`;
    } catch {}
    setResult({ ok: true, text: who ? `Welcome in, ${who.split(' ')[0]}` : t('checkedIn'), sub });
  };

  const checkIn = async (memberId: number, method: 'manual', name?: string) => {
    try {
      await api.post('/checkins', { member_id: memberId, method });
      await welcome(memberId, name);
    } catch (e) {
      setResult({ ok: false, text: 'Not checked in', sub: e instanceof Error ? e.message : 'Failed' });
    }
  };

  const onScan = async ({ data }: { data: string }) => {
    if (busy.current) return;
    busy.current = true;
    setScanning(false);
    try {
      const ci = await api.post<{ member_id: number }>('/checkins', { qr: data });
      await welcome(ci.member_id);
    } catch (e) {
      setResult({ ok: false, text: 'Not checked in', sub: e instanceof Error ? e.message : 'Failed' });
    }
    setTimeout(() => (busy.current = false), 1500);
  };

  const search = async () => {
    setErr(null);
    try {
      const page = await api.get<Page<Member>>(`/members?page_size=10&q=${encodeURIComponent(q.trim())}`);
      setFound(page.items);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Search failed');
    }
  };

  return (
    <View style={{ flex: 1 }}>
      <Screen hero={<Hero compact kicker="Front desk" title={t('checkIn')} subtitle="Scan the member's pass or search by name" />}>
        {scanning ? (
          <View style={{ height: 340, borderRadius: 20, overflow: 'hidden', marginBottom: 12, borderWidth: 3, borderColor: C.brand }}>
            <CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={onScan} />
          </View>
        ) : null}
        {perm?.granted ? (
          scanning ? (
            <Button title={t('cancel')} kind="secondary" onPress={() => setScanning(false)} />
          ) : (
            <ScanButton label={t('scanQr')} onPress={() => setScanning(true)} />
          )
        ) : (
          <Card style={{ alignItems: 'center', paddingVertical: 24 }}>
            <Icon name="camera-outline" size={44} color={C.brand} />
            <Muted style={{ textAlign: 'center', marginVertical: 10 }}>{t('cameraPermission')}</Muted>
            <View style={{ alignSelf: 'stretch' }}>
              <Button title={t('allow')} onPress={requestPerm} />
            </View>
          </Card>
        )}

        <Section title={t('orSearch')} />
        <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 8 }}>
          <Icon name="magnify" size={22} color={C.muted} style={{ position: 'absolute', left: 12, zIndex: 1 }} />
          <TextInput
            style={[s.input, { flex: 1, paddingLeft: 42 }]}
            placeholder={t('search')}
            placeholderTextColor={C.muted}
            value={q}
            onChangeText={setQ}
            onSubmitEditing={search}
            returnKeyType="search"
          />
        </View>
        <ErrorText error={err} />
        {found.map((m) => (
          <PressScale key={m.id} haptic="medium" onPress={() => checkIn(m.id, 'manual', m.name)}>
            <Card style={{ paddingVertical: 12 }}>
              <Row style={{ gap: 12 }}>
                <View style={{ flex: 1 }}>
                  <Text style={{ fontWeight: '800', fontSize: 16, color: C.text }}>{m.name}</Text>
                  <Muted>{m.phone}</Muted>
                </View>
                <View style={{ backgroundColor: C.brand, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8, flexDirection: 'row', gap: 4, alignItems: 'center' }}>
                  <Icon name="login" size={16} color={C.onBrand} />
                  <Text style={{ color: C.onBrand, fontWeight: '900' }}>{t('checkIn')}</Text>
                </View>
              </Row>
            </Card>
          </PressScale>
        ))}
      </Screen>
      {result ? <Celebrate ok={result.ok} title={result.text} subtitle={result.sub} onDone={() => setResult(null)} /> : null}
    </View>
  );
}

/** Big round scan button with a slow pulse ring. */
function ScanButton({ label, onPress }: { label: string; onPress: () => void }) {
  const { C } = useTheme();
  const [pulse] = useState(() => new Animated.Value(0));
  useEffect(() => {
    const loop = Animated.loop(Animated.timing(pulse, { toValue: 1, duration: 1800, useNativeDriver: Platform.OS !== 'web' }));
    loop.start();
    return () => loop.stop();
  }, [pulse]);
  return (
    <View style={{ alignItems: 'center', paddingVertical: 18 }}>
      <Animated.View
        style={{
          position: 'absolute',
          top: 18,
          width: 180,
          height: 180,
          borderRadius: 90,
          backgroundColor: C.brand,
          opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.35, 0] }),
          transform: [{ scale: pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 1.35] }) }],
        }}
      />
      <PressScale haptic="medium" onPress={onPress} accessibilityRole="button" accessibilityLabel={label}
        style={{ width: 180, height: 180, borderRadius: 90, backgroundColor: C.brand, alignItems: 'center', justifyContent: 'center' }}>
        <Icon name="qrcode-scan" size={64} color={C.onBrand} />
        <Text style={{ fontFamily: DISPLAY, fontSize: 24, color: C.onBrand, marginTop: 6, letterSpacing: 1 }}>{label}</Text>
      </PressScale>
    </View>
  );
}
