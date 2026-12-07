import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text } from 'react-native';

import { Badge, Button, Card, ErrorText, H1, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { Booking } from '@/lib/types';

/** Roster + attendance for staff and the class's trainer. */
export default function ClassRoster() {
  const { C } = useTheme();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useI18n();
  const [present, setPresent] = useState<Set<number>>(new Set());
  const [rows, error, reload] = useLoad(async () => {
    const r = await api.get<Booking[]>(`/classes/${id}/bookings`);
    setPresent(new Set(r.filter((b) => b.status === 'attended').map((b) => b.member_id)));
    return r;
  }, [id]);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const active = rows?.filter((r) => ['booked', 'attended', 'no_show'].includes(r.status)) ?? [];
  const toggle = (mid: number) =>
    setPresent((p) => {
      const n = new Set(p);
      if (n.has(mid)) n.delete(mid);
      else n.add(mid);
      return n;
    });

  return (
    <Screen edges={['bottom']} onRefresh={reload}>
      <H1>{t('roster')}</H1>
      <ErrorText error={error ?? err} />
      {msg ? <Text style={{ color: C.ok, fontWeight: '700' }}>{msg}</Text> : null}
      {!rows ? (error ? null : <Loading />) : null}
      {active.map((r) => (
        <Pressable key={r.id} onPress={() => toggle(r.member_id)}>
          <Card style={present.has(r.member_id) ? { borderLeftWidth: 4, borderLeftColor: C.ok } : undefined}>
            <Row style={{ justifyContent: 'space-between' }}>
              <Text style={{ fontWeight: '700', color: C.text }}>
                {present.has(r.member_id) ? '☑ ' : '☐ '}
                {r.member_name}
              </Text>
              <Badge status={r.status} />
            </Row>
          </Card>
        </Pressable>
      ))}
      {rows?.filter((r) => r.status === 'waitlist').map((r) => (
        <Muted key={r.id}>
          {t('waitlist')}: {r.member_name}
        </Muted>
      ))}
      {active.length ? (
        <Button
          title={t('markAttendance')}
          onPress={async () => {
            setErr(null);
            try {
              await api.post(`/classes/${id}/attendance`, { attended_member_ids: [...present] });
              setMsg(t('done'));
              await reload();
            } catch (e) {
              setErr(e instanceof Error ? e.message : 'Failed');
            }
          }}
        />
      ) : null}
    </Screen>
  );
}
