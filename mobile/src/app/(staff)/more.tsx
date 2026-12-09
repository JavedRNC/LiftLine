import { useRouter } from 'expo-router';
import { Pressable, Text } from 'react-native';

import { AccountCard, ProfileHero } from '@/components/account';
import { Badge, Card, H2, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { niceDateTime } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { ClassItem } from '@/lib/types';

export default function More() {
  const { C } = useTheme();
  const { t } = useI18n();
  const { gym } = useAuth();
  const router = useRouter();
  const hasClasses = !!gym?.modules.includes('classes');
  const [classes, , reload] = useLoad(
    async () => (hasClasses ? api.get<ClassItem[]>('/classes') : []),
    [hasClasses],
  );
  return (
    <Screen onRefresh={reload} hero={<ProfileHero />}>
      <AccountCard />
      {hasClasses ? (
        <>
          <H2>{t('classes')}</H2>
          {classes?.map((c) => (
            <Pressable key={c.id} onPress={() => router.push(`/class/${c.id}`)}>
              <Card>
                <Row style={{ justifyContent: 'space-between' }}>
                  <Text style={{ fontWeight: '700', color: C.text }}>{c.title}</Text>
                  <Badge status="booked" label={`${c.booked}/${c.capacity}`} />
                </Row>
                <Muted>{niceDateTime(c.starts_at)}</Muted>
              </Card>
            </Pressable>
          ))}
        </>
      ) : null}
      <Muted style={{ marginTop: 16, textAlign: 'center' }}>
        Plans, staff, payroll, imports and reports are in the LiftLine web portal.
      </Muted>
    </Screen>
  );
}
