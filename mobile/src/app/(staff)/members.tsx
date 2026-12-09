import { useRouter } from 'expo-router';
import { useState } from 'react';
import { TextInput } from 'react-native';


import { Hero, Icon, PersonRow, PressScale } from '@/components/gym';
import { Empty, ErrorText, Loading, Screen, useLoad, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useI18n } from '@/lib/i18n';
import type { Member, Page } from '@/lib/types';

export default function Members() {
  const { C, s } = useTheme();
  const { t } = useI18n();
  const { can } = useAuth();
  const router = useRouter();
  const [q, setQ] = useState('');
  const [query, setQuery] = useState('');
  const [page, error, reload] = useLoad(
    () => api.get<Page<Member>>(`/members?page_size=50${query ? `&q=${encodeURIComponent(query)}` : ''}`),
    [query],
  );
  return (
    <Screen
      onRefresh={reload}
      hero={
        <Hero
          compact
          kicker={page ? `${page.total} total` : undefined}
          title={t('members')}
          right={
            can('members:edit') ? (
              <PressScale
                haptic="medium"
                onPress={() => router.push('/member/new')}
                accessibilityLabel={t('addMember')}
                style={{ width: 52, height: 52, borderRadius: 26, backgroundColor: C.brand, alignItems: 'center', justifyContent: 'center' }}>
                <Icon name="account-plus" size={26} color={C.onBrand} />
              </PressScale>
            ) : undefined
          }
        />
      }>
      <TextInput
        style={[s.input, { marginBottom: 12 }]}
        placeholder={t('search')}
        placeholderTextColor={C.muted}
        value={q}
        onChangeText={setQ}
        onSubmitEditing={() => setQuery(q.trim())}
        returnKeyType="search"
        autoCorrect={false}
      />
      <ErrorText error={error} />
      {!page ? (
        error ? null : <Loading />
      ) : page.items.length === 0 ? (
        <Empty text={t('nothingYet')} />
      ) : (
        <>
          {page.items.map((m) => (
            <PersonRow key={m.id} title={m.name} sub={`${m.member_no ? `#${m.member_no} · ` : ''}${m.phone}`} onPress={() => router.push(`/member/${m.id}`)} />
          ))}
        </>
      )}
    </Screen>
  );
}
