import { PTCard } from '@/components/engage';
import { Empty, ErrorText, Loading, Screen, useLoad } from '@/components/ui';
import { Hero } from '@/components/gym';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { PTSub } from '@/lib/types';

/** Trainer's active PT clients; tick off a session after each workout. */
export default function TrainerPT() {
  const { t } = useI18n();
  const [rows, error, reload] = useLoad(() => api.get<PTSub[]>('/pt/my-clients'));
  return (
    <Screen onRefresh={reload} hero={<Hero compact kicker="Coach" title={t('ptSessions')} subtitle="Tick off each session after it's done" />}>
      <ErrorText error={error} />
      {!rows ? (error ? null : <Loading />) : rows.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {rows?.map((s) => <PTCard key={s.id} sub={s} onMark onChanged={reload} />)}
    </Screen>
  );
}
