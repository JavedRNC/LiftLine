import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { TextInput } from 'react-native';

import { WeightBars, WorkoutView } from '@/components/programs';
import { Button, Card, ErrorText, Field, H1, H2, Loading, Muted, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { Measurement, Member, WorkoutPlan } from '@/lib/types';

/**
 * Trainer view of an assigned member: plans, progress, and a quick plan builder.
 * Plan lines use a simple text format, one exercise per line:  "mon: Bench press 4x8 @40kg"
 */
function parseLines(text: string) {
  return text
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean)
    .map((l) => {
      const m = /^(\w+)\s*:\s*(.+?)(?:\s+(\d+)\s*x\s*([\w-]+))?(?:\s*@\s*(\S+))?$/i.exec(l);
      if (!m) return { day: 'day1', exercise: l.slice(0, 80), sets: null, reps: null, weight: null, notes: null };
      return {
        day: m[1].toLowerCase().slice(0, 16),
        exercise: m[2].slice(0, 80),
        sets: m[3] ? Number(m[3]) : null,
        reps: m[4] ?? null,
        weight: m[5] ?? null,
        notes: null,
      };
    });
}

export default function Trainee() {
  const { C, s } = useTheme();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const [title, setTitle] = useState('');
  const [lines, setLines] = useState('');
  const [weight, setWeight] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [data, error, reload] = useLoad(async () => {
    const [m, plans, meas] = await Promise.all([
      api.get<Member>(`/members/${id}`),
      api.get<WorkoutPlan[]>(`/members/${id}/workout-plans`),
      api.get<Measurement[]>(`/members/${id}/measurements`),
    ]);
    return { m, plans, meas };
  }, [id]);

  const run = async (fn: () => Promise<unknown>) => {
    setErr(null);
    try {
      await fn();
      await reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };

  if (!data) return <Screen edges={['bottom']}>{error ? <ErrorText error={error} /> : <Loading />}</Screen>;
  return (
    <Screen edges={['bottom']} onRefresh={reload}>
      <H1>{data.m.name}</H1>
      <ErrorText error={err} />
      {data.plans.map((p) => (
        <WorkoutView key={p.id} plan={p} interactive={false} />
      ))}
      <WeightBars data={data.meas} />
      <Card>
        <H2>{t('addMeasurement')}</H2>
        <Field label={t('weightKg')} value={weight} onChangeText={setWeight} keyboardType="decimal-pad" />
        <Button
          kind="secondary"
          title={t('save')}
          onPress={() => run(async () => {
            await api.post(`/members/${id}/measurements`, { weight_kg: Number(weight) });
            setWeight('');
          })}
        />
      </Card>
      <Card>
        <H2>New workout plan</H2>
        <Field label="Title" value={title} onChangeText={setTitle} />
        <Muted>{'One per line, e.g. "mon: Bench press 4x8 @40kg"'}</Muted>
        <TextInput
          multiline
          value={lines}
          onChangeText={setLines}
          style={[s.input, { minHeight: 140, marginVertical: 8, textAlignVertical: 'top' }]}
          placeholderTextColor={C.muted}
          placeholder={'mon: Squat 4x8 @60kg\nmon: Lunges 3x12\nwed: Deadlift 3x5 @80kg'}
        />
        <Button
          title={t('save')}
          disabled={!title.trim() || !lines.trim()}
          onPress={() => run(async () => {
            await api.post(`/members/${id}/workout-plans`, { title: title.trim(), items: parseLines(lines) });
            setTitle('');
            setLines('');
          })}
        />
      </Card>
    </Screen>
  );
}
