import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text } from 'react-native';

import { Button, Card, Chips, ErrorText, Field, H2, Muted, Screen, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useI18n } from '@/lib/i18n';
import type { MemberCreated } from '@/lib/types';

export default function NewMember() {
  const { C } = useTheme();
  const { t } = useI18n();
  const router = useRouter();
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [referral, setReferral] = useState('');
  const [gender, setGender] = useState<'male' | 'female' | 'other'>('male');
  const [err, setErr] = useState<string | null>(null);
  const [created, setCreated] = useState<MemberCreated | null>(null);

  const save = async () => {
    setErr(null);
    try {
      setCreated(
        await api.post<MemberCreated>('/members', {
          name: name.trim(),
          phone: phone.trim(),
          email: email.trim() || undefined,
          gender,
          create_login: true,
          referral_code: referral.trim() || undefined,
        }),
      );
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Could not save');
    }
  };

  if (created) {
    return (
      <Screen edges={['bottom']}>
        <H2>{created.member.name}</H2>
        <Card>
          <Muted>{t('gymCode')} / {t('loginId')}</Muted>
          <Text style={{ fontSize: 18, fontWeight: '700', color: C.text }}>{created.login_id}</Text>
          <Muted style={{ marginTop: 8 }}>{t('tempPassword')}</Muted>
          <Text selectable style={{ fontSize: 22, fontWeight: '800', color: C.brand }}>{created.temp_password}</Text>
        </Card>
        <Button title={t('sellPlan')} onPress={() => router.replace(`/member/${created.member.id}`)} />
      </Screen>
    );
  }

  return (
    <Screen edges={['bottom']}>
      <Field label={t('name')} value={name} onChangeText={setName} />
      <Field label={t('phone')} value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
      <Field label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" />
      <Field label={t('referralCode')} value={referral} onChangeText={setReferral} autoCapitalize="characters" />
      <Chips
        value={gender}
        onChange={setGender}
        options={[
          { value: 'male', label: 'Male' },
          { value: 'female', label: 'Female' },
          { value: 'other', label: 'Other' },
        ]}
      />
      <ErrorText error={err} />
      <Button title={t('save')} onPress={save} />
    </Screen>
  );
}
