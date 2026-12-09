import { useRouter } from 'expo-router';
import { Pressable, Text } from 'react-native';

import { AccountCard, ProfileHero } from '@/components/account';
import { ReferralCard } from '@/components/engage';
import { Badge, Card, H2, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { niceDate, rupees } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { Payment, Referral } from '@/lib/types';

export default function MemberProfile() {
  const { C } = useTheme();
  const { t } = useI18n();
  const router = useRouter();
  const [payments, , reload] = useLoad(() => api.get<Payment[]>('/me/payments'));
  const [referral] = useLoad(() => api.get<Referral>('/me/referral'));
  return (
    <Screen onRefresh={reload} hero={<ProfileHero />}>
      <AccountCard />
      {referral ? <ReferralCard r={referral} /> : null}
      <H2>{t('payments')}</H2>
      {payments?.map((p) => (
        <Pressable key={p.id} onPress={() => router.push(`/invoice/${p.id}`)}>
          <Card>
            <Row style={{ justifyContent: 'space-between' }}>
              <Text style={{ fontWeight: '700', color: C.text }}>{rupees(p.amount_paise)}</Text>
              <Badge status={p.status} />
            </Row>
            <Muted>
              {niceDate(p.paid_at)} · {p.method.toUpperCase()} · {p.invoice_no ?? ''} · {t('receipt')} ›
            </Muted>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
