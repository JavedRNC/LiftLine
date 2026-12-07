import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, TextInput } from 'react-native';

import { Button, Card, Empty, ErrorText, H1, Loading, Muted, Row, Screen, useLoad, useTheme } from '@/components/ui';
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
    <Screen onRefresh={reload}>
      <Row style={{ justifyContent: 'space-between' }}>
        <H1>{t('members')}</H1>
        {can('members:edit') ? <Button small title={`+ ${t('addMember')}`} onPress={() => router.push('/member/new')} /> : null}
      </Row>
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
          <Muted style={{ marginBottom: 8 }}>{page.total} total</Muted>
          {page.items.map((m) => (
            <Pressable key={m.id} onPress={() => router.push(`/member/${m.id}`)}>
              <Card>
                <Text style={{ fontWeight: '700', fontSize: 16, color: C.text }}>{m.name}</Text>
                <Muted>{m.phone}</Muted>
              </Card>
            </Pressable>
          ))}
        </>
      )}
    </Screen>
  );
}
