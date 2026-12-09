import { useRouter } from 'expo-router';
import { Pressable, Text, View } from 'react-native';

import { AccountCard, ProfileHero } from '@/components/account';
import { ResetPassword } from '@/components/reset';
import { Badge, Card, H2, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { niceDateTime } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { ClassItem } from '@/lib/types';

export default function More() {
  const { C } = useTheme();
  const { t } = useI18n();
  const { gym, can, me } = useAuth();
  const router = useRouter();
  const hasClasses = !!gym?.modules.includes('classes');
  const [classes, , reload] = useLoad(
    async () => (hasClasses ? api.get<ClassItem[]>('/classes') : []),
    [hasClasses],
  );
  const owner = can('staff:manage');
  const [staff, , reloadTeam] = useLoad(
    async () => (owner ? api.get<{ id: number; name: string; role: string; login_id: string; active: boolean }[]>('/staff') : []),
    [owner],
  );
  const team = staff?.filter((u) => u.active && u.role !== 'owner' && u.id !== me?.id);
  return (
    <Screen onRefresh={async () => { await Promise.all([reload(), reloadTeam()]); }} hero={<ProfileHero />}>
      {can('staff:manage') && team?.length ? (
        <Card>
          <H2>{t('team')}</H2>
          {team.map((u) => (
            <View key={u.id} style={{ paddingVertical: 8, borderTopWidth: 1, borderTopColor: C.line }}>
              <Row style={{ justifyContent: 'space-between' }}>
                <View style={{ flex: 1 }}>
                  <Text style={{ fontWeight: '800', color: C.text }}>{u.name}</Text>
                  <Muted>
                    {u.role.replace('_', ' ')} · {u.login_id}
                  </Muted>
                </View>
              </Row>
              <ResetPassword small path={`/staff/${u.id}/reset-password`} name={u.name} />
            </View>
          ))}
        </Card>
      ) : null}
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
