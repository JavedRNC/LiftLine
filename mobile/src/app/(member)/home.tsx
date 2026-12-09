import * as WebBrowser from 'expo-web-browser';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text, View } from 'react-native';

import { Badge, Button, Card, ErrorText, H2, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { daysLeft, niceDate, rupees } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { Card as CardData, MemberDetail, Membership, PayLink, Payment, Plan, Stats } from '@/lib/types';
import { IdCard } from '@/components/engage';
import { Bar, Hero, HeroChip, Icon, QuickAction, Ring, Section } from '@/components/gym';
import { MemberUpiPay } from '@/components/upi';

export default function MemberHome() {
  const { C } = useTheme();
  const { gym } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [err, setErr] = useState<string | null>(null);
  const [data, error, reload] = useLoad(async () => {
    const [me, plans, history, payments, card, stats] = await Promise.all([
      api.get<MemberDetail>('/members/me'),
      api.get<Plan[]>('/plans'),
      api.get<Membership[]>('/me/memberships'),
      api.get<Payment[]>('/me/payments'),
      api.get<CardData>('/me/card'),
      api.get<Stats>('/me/stats'),
    ]);
    return { me, plans, history, payments, card, stats };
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
  const { me, plans, history, payments, card, stats } = data;
  const cur = me.current_membership;
  const owing = history.find((m) => m.balance_paise > 0 && ['pending_payment', 'active', 'frozen'].includes(m.status));
  const planName = (id: number) => plans.find((p) => p.id === id)?.name ?? 'Plan';
  const left = cur ? daysLeft(cur.end_date) : 0;
  const online = !!gym?.online_payments;
  const upiWaiting = !!owing && payments.some(
    (p) => p.membership_id === owing.id && p.method === 'upi' && p.status === 'created',
  );

  const plan = cur ? plans.find((p) => p.id === cur.membership_plan_id) : undefined;
  const hour = new Date().getHours();
  const greet = hour < 12 ? 'Rise & grind' : hour < 17 ? 'Keep pushing' : 'Evening session';
  const first = me.name.split(' ')[0];

  return (
    <Screen
      onRefresh={reload}
      overlap
      hero={
        <Hero
          kicker={gym?.name}
          title={`Hi, ${first}`}
          subtitle={greet}
          right={
            cur ? (
              <Ring
                value={left}
                max={plan?.duration_days ?? 30}
                center={left}
                label={t('daysLeft')}
                size={104}
                stroke={10}
                color={left <= 7 ? C.warn : C.brand}
                track="rgba(255,255,255,0.14)"
                textColor="#FFFFFF"
              />
            ) : undefined
          }>
          <Row style={{ gap: 10 }}>
            <HeroChip
              icon="fire"
              text={stats.current_streak ? `${stats.current_streak} ${t('streak')}` : t('startStreak')}
              color="#FB923C"
            />
            <HeroChip icon="calendar-check" text={`${stats.visits_this_month} ${t('thisMonth')}`} color={C.brand} />
          </Row>
        </Hero>
      }>
      <Card style={{ paddingVertical: 14 }}>
        <Row style={{ justifyContent: 'space-between' }}>
          <QuickAction icon="calendar-star" label={t('classes')} onPress={() => router.push('/(member)/book')} />
          <QuickAction icon="dumbbell" label={t('plans')} onPress={() => router.push('/(member)/programs')} />
          <QuickAction icon="chart-line" label={t('progress')} onPress={() => router.push('/(member)/progress')} />
          <QuickAction icon="account-group" label={t('referFriend')} onPress={() => router.push('/(member)/me')} />
        </Row>
      </Card>

      <Card>
        {cur ? (
          <>
            <Row style={{ justifyContent: 'space-between' }}>
              <Row style={{ gap: 10, flex: 1 }}>
                <View style={{ width: 40, height: 40, borderRadius: 12, backgroundColor: C.brandSoft, alignItems: 'center', justifyContent: 'center' }}>
                  <Icon name="card-account-details-star" size={22} color={C.brand} />
                </View>
                <View style={{ flex: 1 }}>
                  <H2>{planName(cur.membership_plan_id)}</H2>
                </View>
              </Row>
              <Badge status={cur.status} />
            </Row>
            <View style={{ marginTop: 10 }}>
              <Bar value={left} max={plan?.duration_days ?? 30} color={left <= 7 ? C.warn : C.brand} track={C.line} />
            </View>
            <Row style={{ justifyContent: 'space-between', marginTop: 8 }}>
              <Muted>
                {left} {t('daysLeft')}
              </Muted>
              <Muted>
                {t('validTill')} {niceDate(cur.end_date)}
              </Muted>
            </Row>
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
        <>
          <Section title={t('yourPass')} />
          <IdCard card={card} />
          <Muted style={{ textAlign: 'center', marginBottom: 12 }}>{t('showAtDesk')}</Muted>
        </>
      ) : null}

      {!owing && (!cur || left <= 10) ? (
        <>
          <Section title={online ? t('renew') : t('renewAtDesk')} />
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
