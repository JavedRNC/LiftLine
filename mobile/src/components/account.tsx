import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text, View } from 'react-native';

import { DISPLAY, Hero, Icon, PressScale } from '@/components/gym';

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
  const { t } = useI18n();
  const router = useRouter();
  const { me, gym, logout } = useAuth();
  const initials = (me?.name ?? '?').split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? '').join('');
  return (
    <Hero
      kicker={gym?.name}
      title={me?.name ?? ''}
      subtitle={
        <View style={{ alignItems: 'flex-start' }}>
          <Text style={{ color: 'rgba(255,255,255,0.72)', fontSize: 15, marginTop: 2 }}>
            {`${ROLE_LABEL[me?.role ?? ''] ?? me?.role ?? ''} · ${me?.login_id ?? ''}`}
          </Text>
          <PressScale
            haptic="medium"
            accessibilityRole="button"
            accessibilityLabel={t('logout')}
            onPress={async () => {
              await logout();
              router.replace('/login');
            }}
            style={{
              marginTop: 12,
              flexDirection: 'row',
              alignItems: 'center',
              gap: 6,
              paddingHorizontal: 14,
              paddingVertical: 8,
              borderRadius: 999,
              backgroundColor: 'rgba(255,255,255,0.12)',
              borderWidth: 1,
              borderColor: 'rgba(255,255,255,0.22)',
            }}>
            <Icon name="logout" size={18} color="#FFF" />
            <Text style={{ color: '#FFF', fontWeight: '800' }}>{t('logout')}</Text>
          </PressScale>
        </View>
      }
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
