import { useRouter } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, Text, View } from 'react-native';

import { Button, ErrorText, Field, H1, Muted, Screen, useTheme } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { useI18n } from '@/lib/i18n';

export default function Login() {
  const { C } = useTheme();
  const { login, gymCode: savedCode, me } = useAuth();
  const { t, toggle } = useI18n();
  const router = useRouter();
  const [gymCode, setGymCode] = useState(savedCode);
  const [loginId, setLoginId] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);

  const superAdmin = me?.role === 'super_admin';

  const submit = async () => {
    setError(null);
    if (!gymCode.trim() || !loginId.trim() || !password) {
      setError('Please fill all fields');
      return;
    }
    try {
      await login(gymCode, loginId, password);
      router.replace('/');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Login failed');
    }
  };

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Screen edges={['top', 'bottom']}>
        <View style={{ marginTop: 48, marginBottom: 32 }}>
          <Text style={{ fontSize: 36, fontWeight: '900', color: C.brand }}>LiftLine</Text>
          <Muted>Gym management made simple</Muted>
        </View>
        <H1>{t('login')}</H1>
        {superAdmin ? <ErrorText error="Platform admins use the web portal." /> : null}
        <Field label={t('gymCode')} value={gymCode} onChangeText={setGymCode} autoCapitalize="none"
          autoCorrect={false} placeholder="e.g. ironzone" />
        <Field label={t('loginId')} value={loginId} onChangeText={setLoginId} autoCapitalize="none"
          autoCorrect={false} keyboardType="default" textContentType="username" />
        <Field label={t('password')} value={password} onChangeText={setPassword} secureTextEntry
          textContentType="password" onSubmitEditing={submit} />
        <ErrorText error={error} />
        <Button title={t('login')} onPress={submit} />
        <Pressable onPress={toggle} style={{ marginTop: 24, alignItems: 'center' }}>
          <Text style={{ color: C.info, fontWeight: '600' }}>{t('language')}</Text>
        </Pressable>
      </Screen>
    </KeyboardAvoidingView>
  );
}
