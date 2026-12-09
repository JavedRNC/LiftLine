import { useEffect, useMemo, useRef, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';

import { Bar, DISPLAY, Icon, IconName, iconFor, LineChart, PressScale, tap } from '@/components/gym';
import { Card, H2, Muted, Row, useTheme } from '@/components/ui';
import { niceDate } from '@/lib/format';
import type { DietPlan, Measurement, WorkoutItem, WorkoutPlan } from '@/lib/types';

const WEEK = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

const fmt = (sec: number) => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`;

/** Workout plan. Members can tick off sets; a rest timer starts after each set. */
export function WorkoutView({ plan, interactive = true }: { plan: WorkoutPlan; interactive?: boolean }) {
  const { C } = useTheme();
  const days = useMemo(() => [...new Set(plan.items.map((i) => i.day))], [plan.items]);
  const today = WEEK[new Date().getDay()];
  const [day, setDay] = useState(days.find((d) => d.toLowerCase().startsWith(today.toLowerCase())) ?? days[0]);
  const [done, setDone] = useState<Record<string, number>>({});
  const [rest, setRest] = useState<{ key: string; left: number } | null>(null);
  const items = plan.items.filter((i) => i.day === day);
  const total = items.reduce((n, i) => n + (i.sets ?? 1), 0);
  const finished = items.reduce((n, i, k) => n + Math.min(done[`${day}-${k}`] ?? 0, i.sets ?? 1), 0);
  const allDone = total > 0 && finished === total;
  const prevAll = useRef(false);
  useEffect(() => {
    if (allDone && !prevAll.current) tap('success');
    prevAll.current = allDone;
  }, [allDone]);

  useEffect(() => {
    if (!rest) return;
    const t = setTimeout(() => {
      if (rest.left <= 1) {
        tap('warning'); // rest over: back to work
        setRest(null);
      } else setRest({ ...rest, left: rest.left - 1 });
    }, 1000);
    return () => clearTimeout(t);
  }, [rest]);

  const hit = (key: string, i: WorkoutItem, setNo: number) => {
    const cur = done[key] ?? 0;
    const next = setNo < cur ? setNo : setNo + 1; // tap a done set to undo back to it
    setDone({ ...done, [key]: next });
    if (next > cur && i.rest_seconds && next < (i.sets ?? 1)) setRest({ key, left: i.rest_seconds });
    else if (next <= cur) setRest(null);
  };

  return (
    <View>
      <Card>
        <H2>{plan.title}</H2>
        {plan.notes ? <Muted>{plan.notes}</Muted> : null}
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingVertical: 10 }}>
          {days.map((d) => {
            const on = d === day;
            return (
              <PressScale
                key={d}
                onPress={() => {
                  setDay(d);
                  setRest(null);
                }}
                style={{
                  paddingHorizontal: 16,
                  paddingVertical: 8,
                  borderRadius: 12,
                  backgroundColor: on ? C.brand : C.bg,
                  borderWidth: 1,
                  borderColor: on ? C.brand : C.line,
                  alignItems: 'center',
                }}>
                <Text style={{ fontFamily: DISPLAY, fontSize: 20, color: on ? C.onBrand : C.text, letterSpacing: 1 }}>{d.toUpperCase()}</Text>
                {d.toLowerCase().startsWith(today.toLowerCase()) ? (
                  <Text style={{ fontSize: 9, fontWeight: '900', color: on ? C.onBrand : C.brand }}>TODAY</Text>
                ) : null}
              </PressScale>
            );
          })}
        </ScrollView>
        {interactive ? (
          <>
            <Row style={{ justifyContent: 'space-between', marginBottom: 6 }}>
              <Text style={{ color: C.text, fontWeight: '800' }}>{allDone ? 'Workout complete! 💪' : `${finished}/${total} sets done`}</Text>
              <Muted>{items.length} exercises</Muted>
            </Row>
            <Bar value={finished} max={total} color={allDone ? C.ok : C.brand} track={C.line} />
          </>
        ) : null}
      </Card>

      {items.map((i, k) => {
        const key = `${day}-${k}`;
        const sets = i.sets ?? 1;
        const n = done[key] ?? 0;
        const complete = n >= sets;
        const resting = rest?.key === key;
        return (
          <Card key={key} style={complete ? { borderColor: C.ok, borderWidth: 1.5 } : undefined}>
            <Row style={{ gap: 12, alignItems: 'flex-start' }}>
              <View
                style={{
                  width: 48,
                  height: 48,
                  borderRadius: 14,
                  backgroundColor: complete ? C.okSoft : C.brandSoft,
                  alignItems: 'center',
                  justifyContent: 'center',
                }}>
                <Icon name={complete ? 'check-bold' : iconFor(i.exercise)} size={26} color={complete ? C.ok : C.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={{ color: C.text, fontWeight: '800', fontSize: 16 }}>{i.exercise}</Text>
                <Row style={{ gap: 8, marginTop: 4, flexWrap: 'wrap' }}>
                  {i.weight ? <Tag icon="weight-kilogram" text={i.weight} /> : null}
                  {i.rest_seconds ? <Tag icon="timer-outline" text={`${i.rest_seconds}s rest`} /> : null}
                </Row>
                {i.notes ? <Muted style={{ marginTop: 4 }}>{i.notes}</Muted> : null}
              </View>
              <View style={{ alignItems: 'flex-end' }}>
                <Text style={{ fontFamily: DISPLAY, fontSize: 30, lineHeight: 32, color: C.text }}>
                  {i.sets ? `${i.sets}×${i.reps ?? ''}` : i.reps ?? ''}
                </Text>
                <Text style={{ fontSize: 10, color: C.muted, fontWeight: '800', letterSpacing: 1 }}>SETS × REPS</Text>
              </View>
            </Row>
            {interactive ? (
              <Row style={{ gap: 8, marginTop: 12, flexWrap: 'wrap' }}>
                {Array.from({ length: sets }, (_, s) => {
                  const on = s < n;
                  return (
                    <PressScale
                      key={s}
                      haptic={on ? 'light' : 'medium'}
                      onPress={() => hit(key, i, s)}
                      accessibilityLabel={`Set ${s + 1}${on ? ' done' : ''}`}
                      style={{
                        width: 40,
                        height: 40,
                        borderRadius: 20,
                        backgroundColor: on ? C.brand : 'transparent',
                        borderWidth: 2,
                        borderColor: on ? C.brand : C.line,
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}>
                      {on ? (
                        <Icon name="check-bold" size={18} color={C.onBrand} />
                      ) : (
                        <Text style={{ fontFamily: DISPLAY, fontSize: 18, color: C.muted }}>{s + 1}</Text>
                      )}
                    </PressScale>
                  );
                })}
              </Row>
            ) : null}
            {resting && rest ? (
              <PressScale
                onPress={() => setRest(null)}
                style={{ marginTop: 12, backgroundColor: C.hero[0], borderRadius: 12, padding: 12, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
                <Icon name="timer-sand" size={22} color={C.brand} />
                <View style={{ flex: 1 }}>
                  <Text style={{ color: '#FFF', fontWeight: '800' }}>Rest</Text>
                  <View style={{ marginTop: 6 }}>
                    <Bar value={rest.left} max={i.rest_seconds ?? 60} color={C.brand} track="rgba(255,255,255,0.15)" height={6} />
                  </View>
                </View>
                <Text style={{ fontFamily: DISPLAY, fontSize: 32, color: '#FFF' }}>{fmt(rest.left)}</Text>
                <Text style={{ color: 'rgba(255,255,255,0.6)', fontSize: 12 }}>skip</Text>
              </PressScale>
            ) : null}
          </Card>
        );
      })}
    </View>
  );
}

function Tag({ icon, text }: { icon: IconName; text: string }) {
  const { C } = useTheme();
  return (
    <Row style={{ gap: 4, backgroundColor: C.bg, borderRadius: 8, paddingHorizontal: 8, paddingVertical: 3 }}>
      <Icon name={icon} size={14} color={C.muted} />
      <Text style={{ color: C.text, fontSize: 12, fontWeight: '700' }}>{text}</Text>
    </Row>
  );
}

const MEAL_ICON: [RegExp, IconName][] = [
  [/break|morning/i, 'coffee'],
  [/pre/i, 'lightning-bolt'],
  [/post/i, 'cup-water'],
  [/snack/i, 'food-apple'],
  [/lunch/i, 'food'],
  [/dinner|night/i, 'food-variant'],
];

export function DietView({ plan }: { plan: DietPlan }) {
  const { C } = useTheme();
  return (
    <Card>
      <H2>{plan.title}</H2>
      {plan.notes ? (
        <Row style={{ gap: 6, marginBottom: 6 }}>
          <Icon name="water" size={16} color={C.info} />
          <Muted>{plan.notes}</Muted>
        </Row>
      ) : null}
      {plan.meals.map((m, n) => {
        const icon = MEAL_ICON.find(([re]) => re.test(m.name))?.[1] ?? 'silverware-fork-knife';
        const last = n === plan.meals.length - 1;
        return (
          <Row key={n} style={{ alignItems: 'stretch', gap: 12 }}>
            <View style={{ alignItems: 'center', width: 40 }}>
              <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: C.brandSoft, alignItems: 'center', justifyContent: 'center' }}>
                <Icon name={icon} size={20} color={C.brand} />
              </View>
              {!last ? <View style={{ flex: 1, width: 2, backgroundColor: C.line, marginVertical: 4 }} /> : null}
            </View>
            <View style={{ flex: 1, paddingBottom: last ? 0 : 16, paddingTop: 2 }}>
              <Row style={{ gap: 8 }}>
                <Text style={{ fontFamily: DISPLAY, fontSize: 20, color: C.text, letterSpacing: 0.5 }}>{m.name.toUpperCase()}</Text>
                <Text style={{ color: C.brand, fontWeight: '800', fontSize: 12 }}>{m.time}</Text>
              </Row>
              <Text style={{ color: C.text, marginTop: 2 }}>{m.items}</Text>
            </View>
          </Row>
        );
      })}
    </Card>
  );
}

/** Weight over time as a line chart (used on the trainer's member screen). */
export function WeightBars({ data }: { data: Measurement[] }) {
  const { C } = useTheme();
  const pts = data.filter((m) => m.weight_kg != null).slice(-12);
  if (pts.length < 2) return null;
  return (
    <Card>
      <H2>Weight</H2>
      <LineChart points={pts.map((m) => ({ label: niceDate(m.measured_on), value: m.weight_kg as number }))} color={C.brand} text={C.card} muted={C.muted} />
    </Card>
  );
}
