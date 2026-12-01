import { Redirect, useRouter } from 'expo-router';
import { useState } from 'react';

import { Button, ErrorText, Field, H1, Muted, Screen } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { useI18n } from '@/lib/i18n';

export default function ChangePassword() {
  const { me, changePassword, logout } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [again, setAgain] = useState('');
  const [error, setError] = useState<string | null>(null);

  if (!me) return <Redirect href="/login" />;

  const submit = async () => {
    setError(null);
    if (next.length < 8) return setError('Use at least 8 characters');
    if (next !== again) return setError('Passwords do not match');
    try {
      await changePassword(current, next);
      router.replace('/');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not change password');
    }
  };

  return (
    <Screen edges={['top', 'bottom']}>
      <H1>{t('setPassword')}</H1>
      <Muted style={{ marginBottom: 16 }}>{t('setPasswordHint')}</Muted>
      <Field label={t('currentPassword')} value={current} onChangeText={setCurrent} secureTextEntry />
      <Field label={t('newPassword')} value={next} onChangeText={setNext} secureTextEntry />
      <Field label={`${t('newPassword')} (again)`} value={again} onChangeText={setAgain} secureTextEntry />
      <ErrorText error={error} />
      <Button title={t('save')} onPress={submit} />
      <Button title={t('logout')} kind="secondary" onPress={async () => { await logout(); router.replace('/login'); }} />
    </Screen>
  );
}
