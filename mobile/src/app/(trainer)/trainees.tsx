import { useRouter } from 'expo-router';
import { Pressable, Text } from 'react-native';

import { Card, Empty, ErrorText, H1, Loading, Muted, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { Member } from '@/lib/types';

export default function Trainees() {
  const { C } = useTheme();
  const { t } = useI18n();
  const router = useRouter();
  const [rows, error, reload] = useLoad(() => api.get<Member[]>('/trainers/me/members'));
  return (
    <Screen onRefresh={reload}>
      <H1>{t('myMembers')}</H1>
      <ErrorText error={error} />
      {!rows ? (error ? null : <Loading />) : rows.length === 0 ? <Empty text={t('nothingYet')} /> : null}
      {rows?.map((m) => (
        <Pressable key={m.id} onPress={() => router.push(`/trainee/${m.id}`)}>
          <Card>
            <Text style={{ fontWeight: '700', fontSize: 16, color: C.text }}>{m.name}</Text>
            <Muted>{m.phone}</Muted>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
