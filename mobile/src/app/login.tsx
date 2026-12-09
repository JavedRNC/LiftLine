import { useRouter } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, Text, View } from 'react-native';

import { Hero, Icon } from '@/components/gym';
import { Button, Card, ErrorText, Field, H1, Muted, Screen, useTheme } from '@/components/ui';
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
  const [forgot, setForgot] = useState(false);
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
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: C.bg }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Screen
        edges={['top', 'bottom']}
        overlap
        hero={
          <Hero kicker="Train · Track · Transform" title="LIFTLINE" subtitle="Your gym, in your pocket">
            <View style={{ flexDirection: 'row', gap: 18, marginBottom: 6 }}>
              {(
                [
                  ['qrcode-scan', 'QR check-in'],
                  ['dumbbell', 'Workouts'],
                  ['fire', 'Streaks'],
                ] as const
              ).map(([icon, label]) => (
                <View key={label} style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
                  <Icon name={icon} size={18} color={C.brand} />
                  <Text style={{ color: 'rgba(255,255,255,0.85)', fontWeight: '700', fontSize: 13 }}>{label}</Text>
                </View>
              ))}
            </View>
          </Hero>
        }>
        <Card style={{ padding: 20 }}>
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
          <Pressable onPress={() => setForgot((v) => !v)} style={{ paddingVertical: 8 }}>
            <Text style={{ color: C.brand, fontWeight: '700', textAlign: 'center' }}>{t('forgotPassword')}</Text>
          </Pressable>
          {forgot ? <Muted style={{ textAlign: 'center' }}>{t('forgotHelp')}</Muted> : null}
        </Card>
        <Pressable onPress={toggle} style={{ marginTop: 8, alignItems: 'center', padding: 8 }}>
          <Text style={{ color: C.brand, fontWeight: '700' }}>{t('language')}</Text>
        </Pressable>
        <Muted style={{ textAlign: 'center', marginTop: 4 }}>Ask your gym for your login ID and first password.</Muted>
      </Screen>
    </KeyboardAvoidingView>
  );
}
