import { useState } from 'react';
import { Text } from 'react-native';

import { Badge, Button, Card, Empty, ErrorText, H1, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { niceDateTime } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { ClassItem } from '@/lib/types';

export default function BookClasses() {
  const { C } = useTheme();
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

  return (
    <Screen onRefresh={reload}>
      <H1>{t('classes')}</H1>
      <ErrorText error={err ?? error} />
      {!classes ? <Loading /> : classes.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {classes?.map((c) => {
        const left = c.capacity - c.booked;
        const mine = c.my_status === 'booked' || c.my_status === 'waitlist';
        return (
          <Card key={c.id}>
            <Row style={{ justifyContent: 'space-between' }}>
              <Text style={{ fontSize: 17, fontWeight: '700', color: C.text }}>{c.title}</Text>
              {c.my_status ? <Badge status={c.my_status} label={c.my_status === 'booked' ? t('booked') : c.my_status === 'waitlist' ? t('waitlist') : undefined} /> : null}
            </Row>
            <Muted>
              {niceDateTime(c.starts_at)} {c.room ? `· ${c.room}` : ''} {c.trainer_name ? `· ${c.trainer_name}` : ''}
            </Muted>
            <Muted style={{ marginVertical: 6 }}>
              {left > 0 ? `${left} ${t('seatsLeft')}` : `${t('full')} · ${t('waitlist')} ${c.waitlist}`}
            </Muted>
            {mine ? (
              <Button small kind="secondary" title={t('cancelBooking')} onPress={() => act(c, 'cancel-booking')} />
            ) : (
              <Button small title={left > 0 ? t('book') : t('waitlist')} onPress={() => act(c, 'book')} />
            )}
          </Card>
        );
      })}
    </Screen>
  );
}
