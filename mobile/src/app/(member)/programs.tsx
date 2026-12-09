import { useState } from 'react';
import { PTCard } from '@/components/engage';
import { DietView, WorkoutView } from '@/components/programs';
import { Hero } from '@/components/gym';
import { Chips, Empty, ErrorText, Loading, Screen, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { DietPlan, PTSub, WorkoutPlan } from '@/lib/types';

export default function Programs() {
  const { t } = useI18n();
  const [tab, setTab] = useState<'workout' | 'diet' | 'pt'>('workout');
  const [data, error, reload] = useLoad(async () => {
    // workout/diet plans are a Pro feature; PT packages work on every plan
    const safe = async <T,>(p: Promise<T[]>) => p.catch(() => [] as T[]);
    return {
      workouts: await safe(api.get<WorkoutPlan[]>('/me/workout-plans')),
      diets: await safe(api.get<DietPlan[]>('/me/diet-plans')),
      pt: await api.get<PTSub[]>('/me/pt'),
    };
  });
  return (
    <Screen
      onRefresh={reload}
      hero={
        <Hero
          compact
          kicker={tab === 'diet' ? 'Fuel up' : tab === 'pt' ? 'With your trainer' : "Today's training"}
          title={tab === 'diet' ? t('diet') : tab === 'pt' ? t('ptSessions') : t('workout')}
        />
      }>
      <Chips
        value={tab}
        onChange={setTab}
        options={[
          { value: 'workout', label: t('workout') },
          { value: 'diet', label: t('diet') },
          { value: 'pt', label: t('ptSessions') },
        ]}
      />
      <ErrorText error={error} />
      {!data ? (
        error ? null : <Loading />
      ) : tab === 'pt' ? (
        data.pt.length ? data.pt.map((p) => <PTCard key={p.id} sub={p} />) : <Empty text={t('nothingYet')} />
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
