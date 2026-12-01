import { CameraView, useCameraPermissions } from 'expo-camera';
import { useRef, useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';

import { Button, C, Card, ErrorText, H1, Muted, Screen, s } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { parseMemberQr } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { Member, Page } from '@/lib/types';

type Result = { ok: boolean; text: string };

export default function CheckInScreen() {
  const { t } = useI18n();
  const { gymCode } = useAuth();
  const [perm, requestPerm] = useCameraPermissions();
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [q, setQ] = useState('');
  const [found, setFound] = useState<Member[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const busy = useRef(false);

  const checkIn = async (memberId: number, method: 'qr' | 'manual', name?: string) => {
    try {
      await api.post('/checkins', { member_id: memberId, method });
      setResult({ ok: true, text: `${t('checkedIn')}${name ? ': ' + name : ''}` });
    } catch (e) {
      setResult({ ok: false, text: e instanceof Error ? e.message : 'Failed' });
    }
  };

  const onScan = async ({ data }: { data: string }) => {
    if (busy.current) return;
    busy.current = true;
    setScanning(false);
    const parsed = parseMemberQr(data);
    if (!parsed || parsed.gym !== gymCode) {
      setResult({ ok: false, text: 'Not a member QR for this gym' });
    } else {
      await checkIn(parsed.memberId, 'qr');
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
    <Screen>
      <H1>{t('checkIn')}</H1>
      {result ? (
        <Card style={{ backgroundColor: result.ok ? '#ECFDF5' : '#FEF2F2' }}>
          <Text style={{ fontSize: 18, fontWeight: '800', color: result.ok ? C.ok : C.bad }}>
            {result.ok ? '✓ ' : '✕ '}
            {result.text}
          </Text>
        </Card>
      ) : null}

      {scanning ? (
        <View style={{ height: 320, borderRadius: 14, overflow: 'hidden', marginBottom: 12 }}>
          <CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={onScan} />
        </View>
      ) : null}
      {perm?.granted ? (
        <Button
          title={scanning ? t('cancel') : t('scanQr')}
          kind={scanning ? 'secondary' : 'primary'}
          onPress={() => {
            setResult(null);
            setScanning(!scanning);
          }}
        />
      ) : (
        <Card>
          <Muted>{t('cameraPermission')}</Muted>
          <Button title={t('allow')} onPress={requestPerm} />
        </Card>
      )}

      <Muted style={{ textAlign: 'center', marginVertical: 12 }}>{t('orSearch')}</Muted>
      <TextInput
        style={[s.input, { marginBottom: 8 }]}
        placeholder={t('search')}
        placeholderTextColor={C.muted}
        value={q}
        onChangeText={setQ}
        onSubmitEditing={search}
        returnKeyType="search"
      />
      <ErrorText error={err} />
      {found.map((m) => (
        <Pressable key={m.id} onPress={() => checkIn(m.id, 'manual', m.name)}>
          <Card>
            <Text style={{ fontWeight: '700', color: C.text }}>{m.name}</Text>
            <Muted>
              {m.phone} · {t('checkIn')} ›
            </Muted>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
