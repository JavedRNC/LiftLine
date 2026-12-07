import { useState } from 'react';
import { Text } from 'react-native';

import { Button, Card, ErrorText, H1, H2, Loading, Muted, Row, Screen, Stat, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { rupees } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { CheckIn, Dashboard, UpiPending } from '@/lib/types';

export default function DashboardScreen() {
  const { C } = useTheme();
  const { gym, can } = useAuth();
  const { t } = useI18n();
  const [d, error, reload] = useLoad(async () => {
    if (can('dashboard:view')) return { kind: 'full' as const, d: await api.get<Dashboard>('/dashboard') };
    return { kind: 'desk' as const, today: await api.get<CheckIn[]>('/checkins/today') };
  });
  const [upiErr, setUpiErr] = useState<string | null>(null);
  const [upi, , reloadUpi] = useLoad(() =>
    can('payments:take') ? api.get<UpiPending[]>('/payments/upi-pending') : Promise.resolve([] as UpiPending[]),
  );
  const decide = async (id: number, ok: boolean) => {
    setUpiErr(null);
    try {
      if (ok) await api.post(`/payments/${id}/confirm`);
      else await api.post(`/payments/${id}/reject`, { reason: 'not received' });
      await Promise.all([reloadUpi(), reload()]);
    } catch (e) {
      setUpiErr(e instanceof Error ? e.message : 'Failed');
    }
  };
  return (
    <Screen onRefresh={async () => { await Promise.all([reload(), reloadUpi()]); }}>
      <Muted>{gym?.name}</Muted>
      <H1>{t('dashboard')}</H1>
      <ErrorText error={error} />
      {upi?.length ? (
        <>
          <H2>{t('upiToConfirm')}</H2>
          <ErrorText error={upiErr} />
          {upi.map((u) => (
            <Card key={u.payment.id}>
              <Row style={{ justifyContent: 'space-between' }}>
                <Text style={{ fontWeight: '700', color: C.text }}>{u.member_name}</Text>
                <Text style={{ fontWeight: '800', color: C.text }}>{rupees(u.payment.amount_paise)}</Text>
              </Row>
              <Muted>{u.payment.note}</Muted>
              <Row style={{ gap: 8 }}>
                <Button small kind="ok" title={t('received')} onPress={() => decide(u.payment.id, true)} />
                <Button small kind="danger" title={t('notReceived')} onPress={() => decide(u.payment.id, false)} />
              </Row>
            </Card>
          ))}
        </>
      ) : null}
      {!d ? (
        error ? null : <Loading />
      ) : d.kind === 'desk' ? (
        <Row style={{ flexWrap: 'wrap', gap: 12 }}>
          <Stat label={t('todaysCheckins')} value={d.today.length} />
        </Row>
      ) : (
        <Row style={{ flexWrap: 'wrap', gap: 12 }}>
          <Stat label={t('activeMembers')} value={d.d.active_members} />
          <Stat label={t('todaysCheckins')} value={d.d.todays_checkins} />
          <Stat label={t('revenueToday')} value={rupees(d.d.revenue_today_paise)} />
          <Stat label={t('revenueMonth')} value={rupees(d.d.revenue_month_paise)} />
          <Stat label={t('expiringSoon')} value={d.d.expiring_7_days} />
          <Stat label={`${t('dues')} (${d.d.members_with_dues})`} value={rupees(d.d.dues_paise)} />
          <Stat label={t('pendingReminders')} value={d.d.pending_reminders} />
          <Stat label="New this month" value={d.d.new_members_month} />
        </Row>
      )}
    </Screen>
  );
}
