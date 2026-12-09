// Owner resets a forgotten password: confirm → temporary password shown once → send it on WhatsApp.
import { useState } from 'react';
import { Alert, Linking, Platform, Share, Text, View } from 'react-native';

import { Icon } from '@/components/gym';
import { Button, ErrorText, Muted, Row, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useI18n } from '@/lib/i18n';

type Result = { login_id: string; name: string; temp_password: string };

function confirm(message: string): Promise<boolean> {
  if (Platform.OS === 'web') return Promise.resolve(globalThis.confirm?.(message) ?? true);
  return new Promise((resolve) =>
    Alert.alert('Reset password', message, [
      { text: 'Cancel', style: 'cancel', onPress: () => resolve(false) },
      { text: 'Reset', style: 'destructive', onPress: () => resolve(true) },
    ]),
  );
}

export function ResetPassword({ path, name, phone, small }: { path: string; name: string; phone?: string | null; small?: boolean }) {
  const { C } = useTheme();
  const { t } = useI18n();
  const { gym } = useAuth();
  const [res, setRes] = useState<Result | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const go = async () => {
    setErr(null);
    if (!(await confirm(`${t('resetConfirm')} ${name}?`))) return;
    try {
      setRes(await api.post<Result>(path, {}));
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };

  if (!res) {
    return (
      <>
        <Button small={small} kind="secondary" title={t('resetPassword')} onPress={go} />
        <ErrorText error={err} />
      </>
    );
  }
  const text =
    `Hi ${res.name.split(' ')[0]}, your LiftLine password has been reset.\n` +
    (gym?.code ? `Gym code: ${gym.code}\n` : '') +
    `Login: ${res.login_id}\nTemporary password: ${res.temp_password}\nYou'll choose your own password when you sign in.`;
  const digits = (phone ?? (/^\+?\d{10,13}$/.test(res.login_id) ? res.login_id : '')).replace(/\D/g, '');
  const wa = digits ? `https://wa.me/${digits.length === 10 ? '91' + digits : digits}?text=${encodeURIComponent(text)}` : null;
  return (
    <View style={{ backgroundColor: C.okSoft, borderRadius: C.radius, padding: 14, marginVertical: 6, borderWidth: 1, borderColor: C.ok }}>
      <Row style={{ gap: 6 }}>
        <Icon name="key-change" size={20} color={C.ok} />
        <Text style={{ color: C.text, fontWeight: '800' }}>{t('passwordResetFor')} {res.name}</Text>
      </Row>
      <Text style={{ color: C.text, marginTop: 8 }}>
        {t('loginId')}: <Text style={{ fontWeight: '800' }}>{res.login_id}</Text>
      </Text>
      <Text selectable style={{ color: C.text, fontSize: 24, fontWeight: '900', letterSpacing: 1, marginVertical: 4 }}>
        {res.temp_password}
      </Text>
      <Muted>{t('resetNote')}</Muted>
      <Row style={{ gap: 8, marginTop: 8 }}>
        {wa ? (
          <View style={{ flex: 1 }}>
            <Button small kind="ok" title="WhatsApp" onPress={() => Linking.openURL(wa)} />
          </View>
        ) : null}
        <View style={{ flex: 1 }}>
          <Button small kind="secondary" title={t('share')} onPress={() => Share.share({ message: text }).then(() => undefined)} />
        </View>
      </Row>
    </View>
  );
}
