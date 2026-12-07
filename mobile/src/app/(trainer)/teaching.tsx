import { useRouter } from 'expo-router';
import { Pressable, Text } from 'react-native';

import { Badge, Card, Empty, ErrorText, H1, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { niceDateTime } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { ClassItem } from '@/lib/types';

export default function Teaching() {
  const { C } = useTheme();
  const { t } = useI18n();
  const { me } = useAuth();
  const router = useRouter();
  const [rows, error, reload] = useLoad(async () => {
    const from = new Date(Date.now() - 86400000 * 2).toISOString();
    const all = await api.get<ClassItem[]>(`/classes?from=${encodeURIComponent(from)}`);
    return all.filter((c) => c.trainer_id === me?.id);
  }, [me?.id]);
  return (
    <Screen onRefresh={reload}>
      <H1>{t('classes')}</H1>
      <ErrorText error={error} />
      {!rows ? (error ? null : <Loading />) : rows.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {rows?.map((c) => (
        <Pressable key={c.id} onPress={() => router.push(`/class/${c.id}`)}>
          <Card>
            <Row style={{ justifyContent: 'space-between' }}>
              <Text style={{ fontWeight: '700', color: C.text }}>{c.title}</Text>
              <Badge status="booked" label={`${c.booked}/${c.capacity}`} />
            </Row>
            <Muted>
              {niceDateTime(c.starts_at)} {c.room ? `· ${c.room}` : ''}
            </Muted>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
