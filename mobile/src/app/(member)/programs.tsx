import { useState } from 'react';
import { DietView, WorkoutView } from '@/components/programs';
import { Chips, Empty, ErrorText, H1, Loading, Screen, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { DietPlan, WorkoutPlan } from '@/lib/types';

export default function Programs() {
  const { t } = useI18n();
  const [tab, setTab] = useState<'workout' | 'diet'>('workout');
  const [data, error, reload] = useLoad(async () => ({
    workouts: await api.get<WorkoutPlan[]>('/me/workout-plans'),
    diets: await api.get<DietPlan[]>('/me/diet-plans'),
  }));
  return (
    <Screen onRefresh={reload}>
      <H1>{t('plans')}</H1>
      <Chips
        value={tab}
        onChange={setTab}
        options={[
          { value: 'workout', label: t('workout') },
          { value: 'diet', label: t('diet') },
        ]}
      />
      <ErrorText error={error} />
      {!data ? (
        error ? null : <Loading />
      ) : tab === 'workout' ? (
        data.workouts.length ? data.workouts.map((w) => <WorkoutView key={w.id} plan={w} />) : <Empty text={t('nothingYet')} />
      ) : data.diets.length ? (
        data.diets.map((d) => <DietView key={d.id} plan={d} />)
      ) : (
        <Empty text={t('nothingYet')} />
      )}
    </Screen>
  );
}
