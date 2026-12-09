import { useRouter } from 'expo-router';

import { Hero, iconFor, PersonRow } from '@/components/gym';
import { Badge, Empty, ErrorText, Loading, Screen, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { niceDateTime } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { ClassItem } from '@/lib/types';

export default function Teaching() {
  const { t } = useI18n();
  const { me } = useAuth();
  const router = useRouter();
  const [rows, error, reload] = useLoad(async () => {
    const from = new Date(Date.now() - 86400000 * 2).toISOString();
    const all = await api.get<ClassItem[]>(`/classes?from=${encodeURIComponent(from)}`);
    return all.filter((c) => c.trainer_id === me?.id);
  }, [me?.id]);
  return (
    <Screen onRefresh={reload} hero={<Hero compact kicker="Coach" title={t('classes')} subtitle="Your classes and attendance" />}>
      <ErrorText error={error} />
      {!rows ? (error ? null : <Loading />) : rows.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {rows?.map((c) => (
        <PersonRow
          key={c.id}
          icon={iconFor(c.title, 'account-group')}
          title={c.title}
          sub={`${niceDateTime(c.starts_at)}${c.room ? ` · ${c.room}` : ''}`}
          right={<Badge status="booked" label={`${c.booked}/${c.capacity}`} />}
          onPress={() => router.push(`/class/${c.id}`)}
        />
      ))}
    </Screen>
  );
}
