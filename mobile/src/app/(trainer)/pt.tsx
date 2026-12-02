import { PTCard } from '@/components/engage';
import { Empty, ErrorText, H1, Loading, Screen, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { PTSub } from '@/lib/types';

/** Trainer's active PT clients; tick off a session after each workout. */
export default function TrainerPT() {
  const { t } = useI18n();
  const [rows, error, reload] = useLoad(() => api.get<PTSub[]>('/pt/my-clients'));
  return (
    <Screen onRefresh={reload}>
      <H1>{t('ptSessions')}</H1>
      <ErrorText error={error} />
      {!rows ? (error ? null : <Loading />) : rows.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {rows?.map((s) => <PTCard key={s.id} sub={s} onMark onChanged={reload} />)}
    </Screen>
  );
}
