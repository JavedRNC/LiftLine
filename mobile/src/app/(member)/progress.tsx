import { useState } from 'react';
import { View } from 'react-native';

import { StatsCard } from '@/components/engage';
import { Hero, HeroChip, LineChart, Section } from '@/components/gym';
import { Button, Card, ErrorText, Field, H2, Loading, Row, Screen, useLoad, useTheme } from '@/components/ui';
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
  const withW = (rows ?? []).filter((m) => m.weight_kg != null);
  const change = withW.length > 1 ? (withW[withW.length - 1].weight_kg as number) - (withW[0].weight_kg as number) : null;

  return (
    <Screen
      onRefresh={async () => { await Promise.all([reload(), reloadStats()]); }}
      hero={
        <Hero kicker={t('progress')} title={latest?.weight_kg ? `${latest.weight_kg} KG` : t('progress')} subtitle={latest ? niceDate(latest.measured_on) : undefined}>
          <Row style={{ gap: 10, flexWrap: 'wrap' }}>
            {latest?.bmi ? <HeroChip icon="scale-bathroom" text={`BMI ${latest.bmi}`} color={C.brand} /> : null}
            {change != null ? (
              <HeroChip
                icon={change <= 0 ? 'trending-down' : 'trending-up'}
                text={`${change > 0 ? '+' : ''}${change.toFixed(1)} kg`}
                color={change <= 0 ? '#4ADE80' : '#FBBF24'}
              />
            ) : null}
            {latest?.body_fat_pct ? <HeroChip icon="water-percent" text={`${latest.body_fat_pct}% fat`} color="#60A5FA" /> : null}
          </Row>
        </Hero>
      }>
      <ErrorText error={error} />
      {!rows ? <Loading /> : null}
      {withW.length > 1 ? (
        <Card>
          <H2>{t('weightKg')}</H2>
          <LineChart
            points={withW.map((m) => ({ label: niceDate(m.measured_on), value: m.weight_kg as number }))}
            color={C.brand}
            text={C.card}
            muted={C.muted}
          />
        </Card>
      ) : null}
      {stats ? <StatsCard stats={stats} /> : null}
      <Section title={t('addMeasurement')} />
      <Card>
        <Row style={{ gap: 10 }}>
          <View style={{ flex: 1 }}>
            <Field label={t('weightKg')} value={weight} onChangeText={setWeight} keyboardType="decimal-pad" />
          </View>
          <View style={{ flex: 1 }}>
            <Field label={t('heightCm')} value={height} onChangeText={setHeight} keyboardType="decimal-pad" />
          </View>
        </Row>
        <Field label={t('waistCm')} value={waist} onChangeText={setWaist} keyboardType="decimal-pad" />
        <ErrorText error={err} />
        <Button title={t('save')} onPress={add} />
      </Card>
    </Screen>
  );
}
