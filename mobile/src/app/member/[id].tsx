import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, Share, Text } from 'react-native';

import { ResetPassword } from '@/components/reset';
import { Badge, Button, Card, Chips, ErrorText, Field, H1, H2, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { daysLeft, niceDate, rupees, toPaise } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { MemberDetail, Membership, PayLink, Payment, Plan, PTPackage, PTSub, Referral, Stats } from '@/lib/types';
import { PTCard } from '@/components/engage';
import { DeskUpiQr } from '@/components/upi';

type Method = 'cash' | 'upi' | 'card';

export default function MemberScreen() {
  const { C } = useTheme();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const { can, gym } = useAuth();
  const router = useRouter();
  const [planId, setPlanId] = useState<string>('');
  const [amount, setAmount] = useState('');
  const [method, setMethod] = useState<Method>('cash');
  const [freezeDays, setFreezeDays] = useState('');
  const [ptPkg, setPtPkg] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [data, error, reload] = useLoad(async () => {
    const [m, history, plans, payments] = await Promise.all([
      api.get<MemberDetail>(`/members/${id}`),
      api.get<Membership[]>(`/members/${id}/memberships`),
      api.get<Plan[]>('/plans'),
      can('payments:view') ? api.get<Payment[]>(`/payments?member_id=${id}`) : Promise.resolve([] as Payment[]),
    ]);
    const [stats, referral, ptSubs, ptPkgs] = await Promise.all([
      api.get<Stats>(`/members/${id}/stats`),
      api.get<Referral>(`/members/${id}/referral`),
      api.get<PTSub[]>(`/pt/subscriptions?member_id=${id}`),
      api.get<PTPackage[]>('/pt/packages'),
    ]);
    return { m, history, plans, payments, stats, referral, ptSubs, ptPkgs };
  }, [id]);

  const run = async (fn: () => Promise<unknown>, ok: string) => {
    setErr(null);
    setMsg(null);
    try {
      await fn();
      setMsg(ok);
      await reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };

  if (!data) return <Screen edges={['bottom']}>{error ? <ErrorText error={error} /> : <Loading />}</Screen>;
  const { m, history, plans, payments, stats, referral, ptSubs, ptPkgs } = data;
  const ptOwing = ptSubs.find((p) => p.balance_paise > 0 && p.status !== 'cancelled');
  const cur = m.current_membership;
  const owing = history.find((x) => x.balance_paise > 0 && ['pending_payment', 'active', 'frozen'].includes(x.status));
  const planName = (pid: number) => plans.find((p) => p.id === pid)?.name ?? 'Plan';

  return (
    <Screen edges={['bottom']} onRefresh={reload}>
      <H1>{m.name}</H1>
      <Muted>
        {m.phone} {m.email ? `· ${m.email}` : ''} · joined {niceDate(m.join_date)}
      </Muted>
      <Muted>
        #{m.member_no ?? '-'} · {stats.total_visits} {t('visits').toLowerCase()} · 🔥 {stats.current_streak}
        {referral.code ? ` · ${t('referralCode').split(' (')[0]}: ${referral.code}` : ''}
        {referral.referred_by ? ` · referred by ${referral.referred_by.name}` : ''}
      </Muted>
      {msg ? <Text style={{ color: C.ok, fontWeight: '700', marginTop: 8 }}>{msg}</Text> : null}
      <ErrorText error={err} />

      <Card style={{ marginTop: 12 }}>
        {cur ? (
          <>
            <Row style={{ justifyContent: 'space-between' }}>
              <H2>{planName(cur.membership_plan_id)}</H2>
              <Badge status={cur.status} />
            </Row>
            <Muted>
              {niceDate(cur.start_date)} – {niceDate(cur.end_date)} · {daysLeft(cur.end_date)} {t('daysLeft')}
            </Muted>
            {cur.status === 'active' && can('checkins:mark') ? (
              <Button kind="ok" title={t('checkIn')} onPress={() => run(() => api.post('/checkins', { member_id: m.id, method: 'manual' }), t('checkedIn'))} />
            ) : null}
          </>
        ) : (
          <Muted>{t('noMembership')}</Muted>
        )}
      </Card>
      {can('staff:manage') && m.active ? (
        <Card>
          <H2>{t('appLogin')}</H2>
          <ResetPassword path={`/members/${m.id}/reset-password`} name={m.name} phone={m.phone} />
        </Card>
      ) : null}

      {owing && can('payments:take') ? (
        <Card style={{ borderLeftWidth: 4, borderLeftColor: C.warn }}>
          <H2>
            {t('balanceDue')}: {rupees(owing.balance_paise)}
          </H2>
          <Field label={t('amount')} value={amount} onChangeText={setAmount} keyboardType="decimal-pad"
            placeholder={String(owing.balance_paise / 100)} />
          <Chips value={method} onChange={setMethod}
            options={[{ value: 'cash', label: t('cash') }, { value: 'upi', label: t('upi') }, { value: 'card', label: t('card') }]} />
          <Button
            title={t('takePayment')}
            onPress={() => {
              const p = amount ? toPaise(amount) : owing.balance_paise;
              if (!p) return setErr('Enter a valid amount');
              setAmount('');
              return run(() => api.post('/payments', { membership_id: owing.id, method, amount_paise: p }), 'Payment saved');
            }}
          />
          {gym?.online_payments ? <Button
            kind="secondary"
            title="Share payment link"
            onPress={() =>
              run(async () => {
                const link = await api.post<PayLink>(`/memberships/${owing.id}/pay-link`);
                await Share.share({ message: `Pay your ${planName(owing.membership_plan_id)} membership: ${link.url}` });
              }, '')
            }
          /> : null}
          {gym?.upi_payments ? <DeskUpiQr membershipId={owing.id} amountPaise={amount ? toPaise(amount) : null} /> : null}
        </Card>
      ) : null}

      {!owing && can('memberships:sell') ? (
        <Card>
          <H2>{t('sellPlan')}</H2>
          <Chips value={planId} onChange={setPlanId}
            options={plans.map((p) => ({ value: String(p.id), label: `${p.name} · ${rupees(p.price_paise)}` }))} />
          <Button
            title={t('sellPlan')}
            disabled={!planId}
            onPress={() => run(() => api.post('/memberships', { member_id: m.id, plan_id: Number(planId) }), 'Plan added — take payment')}
          />
        </Card>
      ) : null}

      {cur && cur.status === 'active' && can('memberships:manage') ? (
        <Card>
          <H2>{t('freeze')}</H2>
          <Field label="Days" value={freezeDays} onChangeText={setFreezeDays} keyboardType="number-pad" />
          <Button kind="secondary" title={t('freeze')}
            onPress={() => run(() => api.post(`/memberships/${cur.id}/freeze`, { days: Number(freezeDays) }), 'Frozen')} />
        </Card>
      ) : null}
      {cur && cur.status === 'frozen' && can('memberships:manage') ? (
        <Button kind="secondary" title="Unfreeze" onPress={() => run(() => api.post(`/memberships/${cur.id}/unfreeze`), 'Unfrozen')} />
      ) : null}

      <H2>{t('ptSessions')}</H2>
      {ptSubs.map((p) => (
        <PTCard key={p.id} sub={p} onMark={can('memberships:sell')} onChanged={reload} />
      ))}
      {ptOwing && can('payments:take') ? (
        <Button
          kind="secondary"
          title={`${t('takePayment')} (PT ${rupees(ptOwing.balance_paise)}, ${method.toUpperCase()})`}
          onPress={() => {
            const p = amount ? toPaise(amount) : ptOwing.balance_paise;
            if (!p) return setErr('Enter a valid amount');
            setAmount('');
            return run(() => api.post('/payments', { pt_subscription_id: ptOwing.id, method, amount_paise: p }), 'Payment saved');
          }}
        />
      ) : null}
      {can('memberships:sell') && ptPkgs.length ? (
        <Card>
          <Muted>{t('sellPt')}</Muted>
          <Chips value={ptPkg} onChange={setPtPkg}
            options={ptPkgs.map((p) => ({ value: String(p.id), label: `${p.name} · ${rupees(p.price_paise)}` }))} />
          <Button small title={t('sellPt')} disabled={!ptPkg}
            onPress={() => run(() => api.post('/pt/subscriptions', { member_id: m.id, package_id: Number(ptPkg) }), 'PT package added')} />
        </Card>
      ) : null}

      <H2>{t('history')}</H2>
      {history.map((h) => (
        <Card key={h.id}>
          <Row style={{ justifyContent: 'space-between' }}>
            <Text style={{ fontWeight: '700', color: C.text }}>{planName(h.membership_plan_id)}</Text>
            <Badge status={h.status} />
          </Row>
          <Muted>
            {niceDate(h.start_date)} – {niceDate(h.end_date)} · {rupees(h.paid_paise)} / {rupees(h.amount_due_paise)}
          </Muted>
        </Card>
      ))}

      {payments.length ? <H2>{t('payments')}</H2> : null}
      {payments.map((p) => (
        <Pressable key={p.id} onPress={() => router.push(`/invoice/${p.id}`)}>
          <Card>
            <Row style={{ justifyContent: 'space-between' }}>
              <Text style={{ fontWeight: '700', color: C.text }}>{rupees(p.amount_paise)}</Text>
              <Badge status={p.status} />
            </Row>
            <Muted>
              {niceDate(p.paid_at)} · {p.method.toUpperCase()} · {p.invoice_no} ›
            </Muted>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
