import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text } from 'react-native';

import { Button, Card, ErrorText, H1, H2, Muted, ThemePicker, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useI18n } from '@/lib/i18n';

/** Name, language switch, staff self check-in/out and logout. */
export function AccountCard() {
  const { C } = useTheme();
  const { me, gym, logout } = useAuth();
  const { t, toggle } = useI18n();
  const router = useRouter();
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const staff = me && me.role !== 'member';

  const staffAction = async (path: string, ok: string) => {
    setErr(null);
    setMsg(null);
    try {
      await api.post(path);
      setMsg(ok);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };

  return (
    <>
      <H1>{me?.name}</H1>
      <Muted style={{ marginBottom: 12 }}>
        {gym?.name} · {me?.role.replace('_', ' ')} · {me?.login_id}
      </Muted>
      {staff ? (
        <Card>
          <Button title={t('staffCheckIn')} kind="ok" onPress={() => staffAction('/staff/attendance/check-in', t('done'))} />
          <Button title={t('staffCheckOut')} kind="secondary" onPress={() => staffAction('/staff/attendance/check-out', t('done'))} />
          {msg ? <Text style={{ color: C.ok, fontWeight: '700', marginTop: 6 }}>{msg}</Text> : null}
          <ErrorText error={err} />
        </Card>
      ) : null}
      <Card>
        <H2>{t('theme')}</H2>
        <ThemePicker resetLabel={t('gymDefault')} />
      </Card>
      <Button title={t('language')} kind="secondary" onPress={toggle} />
      <Button
        title={t('logout')}
        kind="danger"
        onPress={async () => {
          await logout();
          router.replace('/login');
        }}
      />
    </>
  );
}
