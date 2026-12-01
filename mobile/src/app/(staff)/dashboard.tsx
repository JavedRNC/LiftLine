import { ErrorText, H1, Loading, Muted, Row, Screen, Stat, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { rupees } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { CheckIn, Dashboard } from '@/lib/types';

export default function DashboardScreen() {
  const { gym, can } = useAuth();
  const { t } = useI18n();
  const [d, error, reload] = useLoad(async () => {
    if (can('dashboard:view')) return { kind: 'full' as const, d: await api.get<Dashboard>('/dashboard') };
    return { kind: 'desk' as const, today: await api.get<CheckIn[]>('/checkins/today') };
  });
  return (
    <Screen onRefresh={reload}>
      <Muted>{gym?.name}</Muted>
      <H1>{t('dashboard')}</H1>
      <ErrorText error={error} />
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
