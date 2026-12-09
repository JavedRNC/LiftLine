import { useRouter } from 'expo-router';
import { Hero, PersonRow } from '@/components/gym';
import { Empty, ErrorText, Loading, Screen, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { Member } from '@/lib/types';

export default function Trainees() {
  const { t } = useI18n();
  const router = useRouter();
  const [rows, error, reload] = useLoad(() => api.get<Member[]>('/trainers/me/members'));
  return (
    <Screen onRefresh={reload} hero={<Hero compact kicker="Coach" title={t('myMembers')} subtitle="Your members and their programs" />}>
      <ErrorText error={error} />
      {!rows ? (error ? null : <Loading />) : rows.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {rows?.map((m) => (
        <PersonRow key={m.id} title={m.name} sub={`${m.member_no ? `#${m.member_no} · ` : ''}${m.phone}`} onPress={() => router.push(`/trainee/${m.id}`)} />
      ))}
    </Screen>
  );
}
