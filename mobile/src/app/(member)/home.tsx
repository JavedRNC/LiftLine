import * as WebBrowser from 'expo-web-browser';
import { useState } from 'react';
import { Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';

import { Badge, Button, C, Card, ErrorText, H1, H2, Loading, Muted, Row, Screen, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { daysLeft, memberQr, niceDate, rupees } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { MemberDetail, Membership, PayLink, Payment, Plan } from '@/lib/types';
import { MemberUpiPay } from '@/components/upi';

export default function MemberHome() {
  const { gym, gymCode } = useAuth();
  const { t } = useI18n();
  const [err, setErr] = useState<string | null>(null);
  const [data, error, reload] = useLoad(async () => {
    const [me, plans, history, payments] = await Promise.all([
      api.get<MemberDetail>('/members/me'),
      api.get<Plan[]>('/plans'),
      api.get<Membership[]>('/me/memberships'),
      api.get<Payment[]>('/me/payments'),
    ]);
    return { me, plans, history, payments };
  });

  const openPay = async (path: string) => {
    setErr(null);
    try {
      const link = await api.post<PayLink>(path);
      await WebBrowser.openBrowserAsync(link.url);
      await reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Could not open payment');
    }
  };

  if (!data) return <Screen>{error ? <ErrorText error={error} /> : <Loading />}</Screen>;
  const { me, plans, history, payments } = data;
  const cur = me.current_membership;
  const owing = history.find((m) => m.balance_paise > 0 && ['pending_payment', 'active', 'frozen'].includes(m.status));
  const planName = (id: number) => plans.find((p) => p.id === id)?.name ?? 'Plan';
  const left = cur ? daysLeft(cur.end_date) : 0;
  const online = !!gym?.online_payments;
  const upiWaiting = !!owing && payments.some(
    (p) => p.membership_id === owing.id && p.method === 'upi' && p.status === 'created',
  );

  return (
    <Screen onRefresh={reload}>
      <Muted>{gym?.name}</Muted>
      <H1>Hi, {me.name.split(' ')[0]}</H1>

      <Card>
        {cur ? (
          <>
            <Row style={{ justifyContent: 'space-between' }}>
              <H2>{planName(cur.membership_plan_id)}</H2>
              <Badge status={cur.status} />
            </Row>
            <Text style={{ fontSize: 40, fontWeight: '900', color: left <= 7 ? C.warn : C.text }}>
              {left} <Text style={{ fontSize: 16, fontWeight: '600', color: C.muted }}>{t('daysLeft')}</Text>
            </Text>
            <Muted>
              {t('validTill')} {niceDate(cur.end_date)}
            </Muted>
          </>
        ) : (
          <H2>{t('noMembership')}</H2>
        )}
      </Card>

      {owing ? (
        <Card style={{ borderLeftWidth: 4, borderLeftColor: C.warn }}>
          <Muted>{t('balanceDue')}</Muted>
          <Text style={{ fontSize: 24, fontWeight: '800', color: C.text }}>{rupees(owing.balance_paise)}</Text>
          {upiWaiting ? (
            <Text style={{ color: C.info, fontWeight: '700', marginTop: 6 }}>{t('upiWaiting')}</Text>
          ) : (
            <>
              {online ? (
                <Button title={t('payNow')} onPress={() => openPay(`/me/memberships/${owing.id}/pay-link`)} />
              ) : null}
              {gym?.upi_payments ? <MemberUpiPay membershipId={owing.id} onClaimed={reload} /> : null}
              {!online && !gym?.upi_payments ? <Muted>{t('payAtDesk')}</Muted> : null}
            </>
          )}
        </Card>
      ) : null}

      {cur || history.length ? (
        <Card style={{ alignItems: 'center' }}>
          <QRCode value={memberQr(gymCode, me.id)} size={180} />
          <Muted style={{ marginTop: 12, textAlign: 'center' }}>{t('showAtDesk')}</Muted>
        </Card>
      ) : null}

      {!owing && (!cur || left <= 10) ? (
        <>
          <H2>{online ? t('renew') : t('renewAtDesk')}</H2>
          {plans.map((p) => (
            <Card key={p.id}>
              <Row style={{ justifyContent: 'space-between' }}>
                <View style={{ flex: 1 }}>
                  <Text style={{ fontWeight: '700', fontSize: 16, color: C.text }}>{p.name}</Text>
                  <Muted>
                    {p.duration_days} days · {rupees(p.price_paise)}
                  </Muted>
                </View>
                {online ? (
                  <Button small title={t('payNow')} onPress={() => openPay(`/me/renew-link?plan_id=${p.id}`)} />
                ) : null}
              </Row>
            </Card>
          ))}
        </>
      ) : null}
      <ErrorText error={err} />
    </Screen>
  );
}
