import { useState } from 'react';
import { Linking, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';

import { Button, ErrorText, Field, Muted, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { rupees } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { UpiRequest } from '@/lib/types';

/** Member: open their UPI app with the amount filled in, then report "I've paid" for staff to confirm. */
export function MemberUpiPay({ membershipId, onClaimed }: { membershipId: number; onClaimed: () => void }) {
  const { C } = useTheme();
  const { t } = useI18n();
  const [req, setReq] = useState<UpiRequest | null>(null);
  const [noApp, setNoApp] = useState(false);
  const [ref, setRef] = useState('');
  const [err, setErr] = useState<string | null>(null);

  const open = async () => {
    setErr(null);
    try {
      const r = await api.get<UpiRequest>(`/memberships/${membershipId}/upi`);
      setReq(r);
      try {
        await Linking.openURL(r.uri);
      } catch {
        setNoApp(true);
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };

  const claim = async () => {
    setErr(null);
    try {
      await api.post(`/me/memberships/${membershipId}/upi-claim`, { reference: ref.trim() || undefined });
      onClaimed();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };

  return (
    <View>
      <Button title={t('payByUpi')} onPress={open} />
      {req ? (
        <View style={{ marginTop: 8 }}>
          {noApp ? (
            <View style={{ alignItems: 'center', marginBottom: 8 }}>
              <Muted>{t('noUpiApp')}</Muted>
              <Text selectable style={{ fontWeight: '800', fontSize: 16, color: C.text, marginVertical: 6 }}>
                {req.upi_id} · {rupees(req.amount_paise)}
              </Text>
              <QRCode value={req.uri} size={160} />
            </View>
          ) : null}
          <Field label={t('upiRef')} value={ref} onChangeText={setRef} autoCapitalize="characters" />
          <Button kind="ok" title={t('iHavePaid')} onPress={claim} />
        </View>
      ) : null}
      <ErrorText error={err} />
    </View>
  );
}

/** Staff: QR the member scans at the desk. */
export function DeskUpiQr({ membershipId, amountPaise }: { membershipId: number; amountPaise?: number | null }) {
  const { C } = useTheme();
  const [req, setReq] = useState<UpiRequest | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const { t } = useI18n();
  const load = async () => {
    setErr(null);
    try {
      const q = amountPaise ? `?amount_paise=${amountPaise}` : '';
      setReq(await api.get<UpiRequest>(`/memberships/${membershipId}/upi${q}`));
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };
  return (
    <View>
      {req ? (
        <View style={{ alignItems: 'center', marginVertical: 8 }}>
          <QRCode value={req.uri} size={200} />
          <Text style={{ fontWeight: '800', fontSize: 18, color: C.text, marginTop: 8 }}>{rupees(req.amount_paise)}</Text>
          <Muted>{req.upi_id}</Muted>
          <Button small kind="secondary" title="Hide" onPress={() => setReq(null)} />
        </View>
      ) : (
        <Button kind="secondary" title={t('showUpiQr')} onPress={load} />
      )}
      <ErrorText error={err} />
    </View>
  );
}
