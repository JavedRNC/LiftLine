import { Linking, Text } from 'react-native';

import { Badge, Button, Card, Empty, ErrorText, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { Hero } from '@/components/gym';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { Reminder } from '@/lib/types';

const KIND: Record<string, string> = {
  expiry_soon: 'Expiring soon',
  expired: 'Expired',
  dues: 'Dues',
  birthday: 'Birthday',
};

export default function Reminders() {
  const { C } = useTheme();
  const { t } = useI18n();
  const [rows, error, reload] = useLoad(() => api.get<Reminder[]>('/reminders/pending'));

  const send = async (r: Reminder) => {
    if (!r.whatsapp_url) return;
    await Linking.openURL(r.whatsapp_url);
    await api.post(`/reminders/${r.id}/sent`);
    await reload();
  };

  return (
    <Screen onRefresh={reload} hero={<Hero compact kicker="WhatsApp" title={t('reminders')} subtitle="One tap to send each reminder" />}>
      <Button
        title={t('generateReminders')}
        kind="secondary"
        onPress={async () => {
          await api.post('/reminders/run');
          await reload();
        }}
      />
      <ErrorText error={error} />
      {!rows ? (
        error ? null : <Loading />
      ) : rows.length === 0 ? (
        <Empty text={t('nothingYet')} />
      ) : (
        rows.map((r) => (
          <Card key={r.id}>
            <Row style={{ justifyContent: 'space-between', marginBottom: 4 }}>
              <Text style={{ fontWeight: '700', color: C.text }}>{r.member_name}</Text>
              <Badge status={r.status} label={KIND[r.kind] ?? r.kind} />
            </Row>
            <Muted>{r.message}</Muted>
            {r.status === 'queued' && r.whatsapp_url ? (
              <Button small kind="ok" title={t('sendWhatsApp')} onPress={() => send(r)} />
            ) : null}
          </Card>
        ))
      )}
    </Screen>
  );
}
