import { useState } from 'react';
import { Text } from 'react-native';

import { StatsCard } from '@/components/engage';
import { WeightBars } from '@/components/programs';
import { Button, Card, ErrorText, Field, H1, H2, Loading, Muted, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { niceDate } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { Measurement, Stats } from '@/lib/types';

export default function Progress() {
  const { C } = useTheme();
  const { t } = useI18n();
  const [weight, setWeight] = useState('');
  const [height, setHeight] = useState('');
  const [waist, setWaist] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [rows, error, reload] = useLoad(() => api.get<Measurement[]>('/me/measurements'));
  const [stats, , reloadStats] = useLoad(() => api.get<Stats>('/me/stats'));

  const num = (v: string) => (v.trim() ? Number(v) : undefined);
  const add = async () => {
    setErr(null);
    try {
      await api.post('/me/measurements', { weight_kg: num(weight), height_cm: num(height), waist_cm: num(waist) });
      setWeight('');
      setWaist('');
      await reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };
  const latest = rows?.[rows.length - 1];

  return (
    <Screen onRefresh={async () => { await Promise.all([reload(), reloadStats()]); }}>
      <H1>{t('progress')}</H1>
      {stats ? <StatsCard stats={stats} /> : null}
      <ErrorText error={error} />
      {!rows ? <Loading /> : null}
      {latest ? (
        <Card>
          <Muted>{niceDate(latest.measured_on)}</Muted>
          <Text style={{ fontSize: 22, fontWeight: '800', color: C.text }}>
            {latest.weight_kg ?? '-'} kg {latest.bmi ? `· BMI ${latest.bmi}` : ''}
          </Text>
        </Card>
      ) : null}
      {rows ? <WeightBars data={rows} /> : null}
      <Card>
        <H2>{t('addMeasurement')}</H2>
        <Field label={t('weightKg')} value={weight} onChangeText={setWeight} keyboardType="decimal-pad" />
        <Field label={t('heightCm')} value={height} onChangeText={setHeight} keyboardType="decimal-pad" />
        <Field label={t('waistCm')} value={waist} onChangeText={setWaist} keyboardType="decimal-pad" />
        <ErrorText error={err} />
        <Button title={t('save')} onPress={add} />
      </Card>
    </Screen>
  );
}
