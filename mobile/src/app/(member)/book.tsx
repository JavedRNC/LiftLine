import { useState } from 'react';
import { Text, View } from 'react-native';

import { Bar, DISPLAY, Hero, Icon, iconFor } from '@/components/gym';

import { Badge, Button, Card, Empty, ErrorText, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { ClassItem } from '@/lib/types';

export default function BookClasses() {
  const { t } = useI18n();
  const [err, setErr] = useState<string | null>(null);
  const [classes, error, reload] = useLoad(() => api.get<ClassItem[]>('/classes'));

  const act = async (c: ClassItem, path: 'book' | 'cancel-booking') => {
    setErr(null);
    try {
      await api.post(`/classes/${c.id}/${path}`);
      await reload();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };

  const mineCount = classes?.filter((c) => c.my_status === 'booked').length ?? 0;
  return (
    <Screen
      onRefresh={reload}
      hero={
        <Hero kicker="Group classes" title={t('classes')} subtitle={mineCount ? `${mineCount} ${t('booked').toLowerCase()}` : 'Find your next session'} compact />
      }>
      <ErrorText error={err ?? error} />
      {!classes ? <Loading /> : classes.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {classes?.map((c) => <ClassCard key={c.id} c={c} onAct={act} />)}
    </Screen>
  );
}

function ClassCard({ c, onAct }: { c: ClassItem; onAct: (c: ClassItem, path: 'book' | 'cancel-booking') => Promise<void> }) {
  const { C } = useTheme();
  const { t } = useI18n();
  const start = new Date(c.starts_at);
  const end = new Date(c.ends_at);
  const left = c.capacity - c.booked;
  const mine = c.my_status === 'booked' || c.my_status === 'waitlist';
  const time = (d: Date) => d.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });
  return (
    <Card style={mine ? { borderColor: C.brand, borderWidth: 1.5 } : undefined}>
      <Row style={{ gap: 14, alignItems: 'flex-start' }}>
        <View style={{ width: 58, borderRadius: 14, overflow: 'hidden', alignItems: 'center', backgroundColor: C.bg, borderWidth: 1, borderColor: C.line }}>
          <View style={{ backgroundColor: C.brand, alignSelf: 'stretch', alignItems: 'center', paddingVertical: 2 }}>
            <Text style={{ color: C.onBrand, fontWeight: '900', fontSize: 11, letterSpacing: 1 }}>
              {start.toLocaleDateString('en-IN', { weekday: 'short' }).toUpperCase()}
            </Text>
          </View>
          <Text style={{ fontFamily: DISPLAY, fontSize: 30, color: C.text, lineHeight: 34 }}>{start.getDate()}</Text>
          <Text style={{ color: C.muted, fontSize: 10, fontWeight: '800', marginBottom: 4 }}>
            {start.toLocaleDateString('en-IN', { month: 'short' }).toUpperCase()}
          </Text>
        </View>
        <View style={{ flex: 1 }}>
          <Row style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <Row style={{ gap: 6, flex: 1 }}>
              <Icon name={iconFor(c.title, 'account-group')} size={20} color={C.brand} />
              <Text style={{ fontFamily: DISPLAY, fontSize: 24, lineHeight: 26, color: C.text, flex: 1 }} numberOfLines={1}>
                {c.title}
              </Text>
            </Row>
            {c.my_status ? (
              <Badge status={c.my_status} label={c.my_status === 'booked' ? t('booked') : c.my_status === 'waitlist' ? t('waitlist') : undefined} />
            ) : null}
          </Row>
          <Row style={{ gap: 6, marginTop: 2 }}>
            <Icon name="clock-outline" size={15} color={C.muted} />
            <Muted>
              {time(start)} – {time(end)}
            </Muted>
          </Row>
          {c.trainer_name || c.room ? (
            <Row style={{ gap: 6, marginTop: 2 }}>
              <Icon name="whistle-outline" size={15} color={C.muted} />
              <Muted>{[c.trainer_name, c.room].filter(Boolean).join(' · ')}</Muted>
            </Row>
          ) : null}
        </View>
      </Row>
      <View style={{ marginTop: 12 }}>
        <Bar value={c.booked} max={c.capacity} color={left > 0 ? C.brand : C.bad} track={C.line} height={6} />
        <Row style={{ justifyContent: 'space-between', marginTop: 4 }}>
          <Muted style={{ fontSize: 12 }}>
            {c.booked}/{c.capacity} spots filled
          </Muted>
          <Text style={{ fontSize: 12, fontWeight: '800', color: left > 0 ? (left <= 3 ? C.warn : C.ok) : C.bad }}>
            {left > 0 ? `${left} ${t('seatsLeft')}` : `${t('full')} · ${t('waitlist')} ${c.waitlist}`}
          </Text>
        </Row>
      </View>
      {mine ? (
        <Button small kind="secondary" title={t('cancelBooking')} onPress={() => onAct(c, 'cancel-booking')} />
      ) : (
        <Button small title={left > 0 ? t('book') : t('waitlist')} onPress={() => onAct(c, 'book')} />
      )}
    </Card>
  );
}
