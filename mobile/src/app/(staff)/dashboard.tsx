import { useState } from 'react';
import { useRouter } from 'expo-router';
import { Text, View } from 'react-native';

import { DISPLAY, Hero, HeroChip, Icon, QuickAction, Ring, Section, StatTile } from '@/components/gym';
import { Badge, Button, Card, ErrorText, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { rupees } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { CheckIn, Dashboard, UpiPending } from '@/lib/types';

export default function DashboardScreen() {
  const { C } = useTheme();
  const { gym, can } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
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
  const full = d?.kind === 'full' ? d.d : null;
  const checkins = full ? full.todays_checkins : d?.kind === 'desk' ? d.today.length : 0;
  return (
    <Screen
      onRefresh={async () => { await Promise.all([reload(), reloadUpi()]); }}
      overlap
      hero={
        <Hero
          kicker={gym?.name}
          title="Today on the floor"
          subtitle={new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}
          right={
            <Ring
              value={checkins}
              max={full ? Math.max(full.active_members, 1) : Math.max(checkins, 1)}
              center={checkins}
              label="in today"
              size={104}
              stroke={10}
              color={C.brand}
              track="rgba(255,255,255,0.14)"
              textColor="#FFF"
            />
          }>
          {full ? (
            <Row style={{ gap: 10, flexWrap: 'wrap' }}>
              <HeroChip icon="cash-multiple" text={`${rupees(full.revenue_today_paise)} today`} color="#4ADE80" />
              {full.expiring_7_days ? <HeroChip icon="alert-circle-outline" text={`${full.expiring_7_days} expiring`} color="#FBBF24" /> : null}
            </Row>
          ) : (
            <HeroChip icon="account-check" text={t('todaysCheckins')} color={C.brand} />
          )}
        </Hero>
      }>
      <Card style={{ paddingVertical: 14 }}>
        <Row style={{ justifyContent: 'space-between' }}>
          <QuickAction icon="qrcode-scan" label={t('checkIn')} onPress={() => router.push('/(staff)/checkin')} />
          <QuickAction icon="account-plus" label={t('addMember')} onPress={() => router.push('/member/new')} />
          <QuickAction icon="account-search" label={t('members')} onPress={() => router.push('/(staff)/members')} />
          <QuickAction icon="whatsapp" label={t('reminders')} onPress={() => router.push('/(staff)/reminders')} />
        </Row>
      </Card>
      <ErrorText error={error} />
      {upi?.length ? (
        <>
          <Section title={t('upiToConfirm')} right={<Badge status="queued" label={String(upi.length)} />} />
          <ErrorText error={upiErr} />
          {upi.map((u) => (
            <Card key={u.payment.id} style={{ borderLeftWidth: 4, borderLeftColor: C.warn }}>
              <Row style={{ justifyContent: 'space-between' }}>
                <Row style={{ gap: 8, flex: 1 }}>
                  <Icon name="cellphone-check" size={20} color={C.warn} />
                  <Text style={{ fontWeight: '800', color: C.text, flex: 1 }}>{u.member_name}</Text>
                </Row>
                <Text style={{ fontFamily: DISPLAY, fontSize: 26, color: C.text }}>{rupees(u.payment.amount_paise)}</Text>
              </Row>
              <Muted>{u.payment.note}</Muted>
              <Row style={{ gap: 8, marginTop: 6 }}>
                <View style={{ flex: 1 }}>
                  <Button small kind="ok" title={t('received')} onPress={() => decide(u.payment.id, true)} />
                </View>
                <View style={{ flex: 1 }}>
                  <Button small kind="danger" title={t('notReceived')} onPress={() => decide(u.payment.id, false)} />
                </View>
              </Row>
            </Card>
          ))}
        </>
      ) : null}
      {!d ? (
        error ? null : <Loading />
      ) : full ? (
        <>
          <Section title="Numbers" />
          <Row style={{ flexWrap: 'wrap', gap: 12 }}>
            <StatTile icon="account-group" label={t('activeMembers')} value={full.active_members} onPress={() => router.push('/(staff)/members')} />
            <StatTile icon="cash-plus" label={t('revenueMonth')} value={full.revenue_month_paise} format={(n) => rupees(n)} tone={C.ok} />
            <StatTile icon="timer-sand" label={t('expiringSoon')} value={full.expiring_7_days} tone={C.warn} onPress={() => router.push('/(staff)/reminders')} />
            <StatTile icon="cash-clock" label={`${t('dues')} (${full.members_with_dues})`} value={full.dues_paise} format={(n) => rupees(n)} tone={C.bad} />
            <StatTile icon="whatsapp" label={t('pendingReminders')} value={full.pending_reminders} tone="#22C55E" onPress={() => router.push('/(staff)/reminders')} />
            <StatTile icon="account-star" label="New this month" value={full.new_members_month} tone={C.info} />
          </Row>
        </>
      ) : null}
    </Screen>
  );
}
