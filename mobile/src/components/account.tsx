import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text, View } from 'react-native';

import { DISPLAY, Hero } from '@/components/gym';

import { Button, Card, ErrorText, H2, ThemePicker, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useI18n } from '@/lib/i18n';

const ROLE_LABEL: Record<string, string> = {
  owner: 'Gym owner', manager: 'Manager', front_desk: 'Front desk', trainer: 'Trainer', member: 'Member',
};

/** Dark banner with the person's initials, name and role. */
export function ProfileHero() {
  const { C } = useTheme();
  const { me, gym } = useAuth();
  const initials = (me?.name ?? '?').split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? '').join('');
  return (
    <Hero
      kicker={gym?.name}
      title={me?.name ?? ''}
      subtitle={`${ROLE_LABEL[me?.role ?? ''] ?? me?.role ?? ''} · ${me?.login_id ?? ''}`}
      right={
        <View style={{ width: 76, height: 76, borderRadius: 38, borderWidth: 3, borderColor: C.brand, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,0.08)' }}>
          <Text style={{ fontFamily: DISPLAY, fontSize: 34, color: '#FFF' }}>{initials}</Text>
        </View>
      }
    />
  );
}

/** Name, language switch, staff self check-in/out and logout. */
export function AccountCard() {
  const { C } = useTheme();
  const { me, logout } = useAuth();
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
