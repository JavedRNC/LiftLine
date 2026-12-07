import { Text, View } from 'react-native';

import { Card, H2, Muted, Row, useTheme } from '@/components/ui';
import type { DietPlan, Measurement, WorkoutPlan } from '@/lib/types';

export function WorkoutView({ plan }: { plan: WorkoutPlan }) {
  const { C } = useTheme();
  const days = [...new Set(plan.items.map((i) => i.day))];
  return (
    <Card>
      <H2>{plan.title}</H2>
      {plan.notes ? <Muted>{plan.notes}</Muted> : null}
      {days.map((d) => (
        <View key={d} style={{ marginTop: 10 }}>
          <Text style={{ fontWeight: '800', color: C.brand, textTransform: 'uppercase' }}>{d}</Text>
          {plan.items.filter((i) => i.day === d).map((i, n) => (
            <Text key={n} style={{ color: C.text, marginTop: 4 }}>
              • {i.exercise}
              {i.sets ? `  ${i.sets} × ${i.reps ?? ''}` : ''}
              {i.weight ? `  @ ${i.weight}` : ''}
              {i.notes ? `  (${i.notes})` : ''}
            </Text>
          ))}
        </View>
      ))}
    </Card>
  );
}

export function DietView({ plan }: { plan: DietPlan }) {
  const { C } = useTheme();
  return (
    <Card>
      <H2>{plan.title}</H2>
      {plan.meals.map((m, n) => (
        <View key={n} style={{ marginTop: 8 }}>
          <Text style={{ fontWeight: '700', color: C.text }}>
            {m.time} · {m.name}
          </Text>
          <Muted>{m.items}</Muted>
        </View>
      ))}
      {plan.notes ? <Muted style={{ marginTop: 8 }}>{plan.notes}</Muted> : null}
    </Card>
  );
}

/** Tiny bar chart of weight over time (no chart library needed). */
export function WeightBars({ data }: { data: Measurement[] }) {
  const { C } = useTheme();
  const pts = data.filter((m) => m.weight_kg != null).slice(-10);
  if (pts.length < 2) return null;
  const ws = pts.map((m) => m.weight_kg as number);
  const min = Math.min(...ws) - 1;
  const max = Math.max(...ws) + 1;
  return (
    <Card>
      <H2>Weight</H2>
      <Row style={{ alignItems: 'flex-end', height: 120, gap: 6 }}>
        {pts.map((m) => (
          <View key={m.id} style={{ flex: 1, alignItems: 'center' }}>
            <Text style={{ fontSize: 10, color: C.muted }}>{m.weight_kg}</Text>
            <View style={{ width: '70%', backgroundColor: C.brand, borderRadius: 4,
              height: 10 + (((m.weight_kg as number) - min) / (max - min)) * 90 }} />
          </View>
        ))}
      </Row>
    </Card>
  );
}

