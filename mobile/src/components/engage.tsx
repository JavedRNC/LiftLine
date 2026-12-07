import * as Sharing from 'expo-sharing';
import { ComponentRef, useRef, useState } from 'react';
import { Image, Platform, Share, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { captureRef } from 'react-native-view-shot';

import { Badge, Button, Card, ErrorText, H2, Muted, Row, useTheme } from '@/components/ui';
import { api } from '@/lib/api';
import { niceDate } from '@/lib/format';
import { useI18n } from '@/lib/i18n';
import type { Card as CardData, PTSub, Referral, Stats } from '@/lib/types';

const initials = (name: string) =>
  name
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? '')
    .join('');

/** Digital member ID card. The QR rotates daily (old screenshots stop working). */
export function IdCard({ card }: { card: CardData }) {
  const { C } = useTheme();
  const { t } = useI18n();
  const ref = useRef<ComponentRef<typeof View>>(null);
  const [err, setErr] = useState<string | null>(null);
  const brand = card.branding.primary_color ?? C.brand;
  const live = card.status === 'active' || card.status === 'frozen';
  const headFg = !live || card.branding.primary_color ? '#FFF' : C.onBrand;

  const share = async () => {
    setErr(null);
    try {
      const uri = await captureRef(ref, { format: 'png', quality: 1 });
      if (await Sharing.isAvailableAsync()) await Sharing.shareAsync(uri, { mimeType: 'image/png' });
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Could not share');
    }
  };

  return (
    <>
      <View ref={ref} collapsable={false} style={{ borderRadius: 18, overflow: 'hidden', backgroundColor: '#FFF', marginBottom: 8, borderWidth: C.dark ? 0 : 1, borderColor: C.line }}>
        <View style={{ backgroundColor: live ? brand : '#DC2626', paddingVertical: 12, paddingHorizontal: 16 }}>
          <Row style={{ justifyContent: 'space-between' }}>
            <Text style={{ color: headFg, fontWeight: '900', fontSize: 17, flex: 1 }} numberOfLines={1}>
              {card.gym_name}
            </Text>
            <Text style={{ color: headFg, fontWeight: '800' }}>{live ? card.member_no : t('expiredCard')}</Text>
          </Row>
        </View>
        <Row style={{ padding: 16, gap: 14, alignItems: 'flex-start' }}>
          <View style={{ flex: 1 }}>
            {card.photo_url ? (
              <Image source={{ uri: card.photo_url }} style={{ width: 64, height: 64, borderRadius: 32, marginBottom: 8 }} />
            ) : (
              <View style={{ width: 64, height: 64, borderRadius: 32, backgroundColor: `${brand}1F`, alignItems: 'center', justifyContent: 'center', marginBottom: 8 }}>
                <Text style={{ fontSize: 22, fontWeight: '900', color: brand }}>{initials(card.name)}</Text>
              </View>
            )}
            <Text style={{ fontSize: 18, fontWeight: '800', color: '#111827' }}>{card.name}</Text>
            <Text style={{ color: '#6B7280' }}>{card.plan_name ?? '-'}</Text>
            <Text style={{ color: '#6B7280' }}>
              {t('validTill')} {niceDate(card.valid_till)}
            </Text>
            <View style={{ marginTop: 6, alignSelf: 'flex-start', borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, backgroundColor: live ? '#DCFCE7' : '#FEE2E2' }}>
              <Text style={{ color: live ? '#15803D' : '#B91C1C', fontSize: 12, fontWeight: '800', textTransform: 'capitalize' }}>{card.status}</Text>
            </View>
          </View>
          <View style={{ alignItems: 'center' }}>
            <QRCode value={card.qr} size={120} />
            <Text style={{ fontSize: 10, color: '#6B7280', marginTop: 4 }}>{t('qrToday')}</Text>
          </View>
        </Row>
      </View>
      {Platform.OS !== 'web' ? <Button small kind="secondary" title={t('shareCard')} onPress={share} /> : null}
      <ErrorText error={err} />
    </>
  );
}

export function StreakChip({ stats }: { stats: Stats }) {
  const { C } = useTheme();
  const { t } = useI18n();
  if (!stats.current_streak) return null;
  return (
    <Text style={{ fontSize: 16, fontWeight: '800', color: C.brand, marginBottom: 8 }}>
      🔥 {stats.current_streak} {t('streak')}
    </Text>
  );
}

const BADGE_ICON: Record<string, string> = {
  first_visit: '🎉', visits_10: '💪', visits_25: '🏋️', visits_50: '🥉', visits_100: '🥈',
  visits_250: '🥇', streak_7: '🔥', streak_30: '⚡', early_bird: '🌅', regular: '📅',
};

export function StatsCard({ stats }: { stats: Stats }) {
  const { C } = useTheme();
  const { t } = useI18n();
  const nb = stats.next_badge;
  return (
    <Card>
      <Row style={{ justifyContent: 'space-between' }}>
        {[
          [t('visits'), stats.total_visits],
          [t('thisMonth'), stats.visits_this_month],
          ['🔥', stats.current_streak],
          [t('longest'), stats.longest_streak],
        ].map(([label, v]) => (
          <View key={String(label)} style={{ alignItems: 'center', flex: 1 }}>
            <Text style={{ fontSize: 22, fontWeight: '900', color: C.text }}>{v}</Text>
            <Text style={{ fontSize: 11, color: C.muted, textAlign: 'center' }}>{label}</Text>
          </View>
        ))}
      </Row>
      {stats.badges.length ? (
        <>
          <H2>{t('badges')}</H2>
          <Row style={{ flexWrap: 'wrap', gap: 8 }}>
            {stats.badges.map((b) => (
              <View key={b.key} style={{ backgroundColor: C.brandSoft, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 6 }}>
                <Text style={{ color: C.text, fontWeight: '700' }}>
                  {BADGE_ICON[b.key] ?? '🏅'} {b.title}
                </Text>
              </View>
            ))}
          </Row>
        </>
      ) : null}
      {nb ? (
        <View style={{ marginTop: 12 }}>
          <Muted>
            {t('nextBadge')}: {nb.title} ({nb.progress}/{nb.target})
          </Muted>
          <View style={{ height: 8, backgroundColor: C.line, borderRadius: 4, marginTop: 4 }}>
            <View style={{ height: 8, borderRadius: 4, backgroundColor: C.brand, width: `${Math.min(100, (nb.progress / nb.target) * 100)}%` }} />
          </View>
        </View>
      ) : null}
    </Card>
  );
}

export function ReferralCard({ r }: { r: Referral }) {
  const { C } = useTheme();
  const { t } = useI18n();
  if (!r.code) return null;
  return (
    <Card>
      <H2>{t('referFriend')}</H2>
      <Muted>{t('yourCode')}</Muted>
      <Text selectable style={{ fontSize: 28, fontWeight: '900', letterSpacing: 3, color: C.brand }}>
        {r.code}
      </Text>
      {r.reward_days ? <Muted>{t('referHint').replace('{days}', String(r.reward_days))}</Muted> : null}
      <Muted style={{ marginTop: 6 }}>
        {r.joined} {t('joinedFriends')} · {r.days_earned} {t('daysEarned')}
        {r.credit_days ? ` · ${r.credit_days} ${t('creditDays')}` : ''}
      </Muted>
      <Button small title={t('share')} onPress={() => Share.share({ message: r.share_message })} />
    </Card>
  );
}

/** PT package summary; `onMark` shows the "mark session" button (trainer / desk). */
export function PTCard({ sub, onMark, onChanged }: { sub: PTSub; onMark?: boolean; onChanged?: () => void }) {
  const { C } = useTheme();
  const { t } = useI18n();
  const [err, setErr] = useState<string | null>(null);
  const mark = async () => {
    setErr(null);
    try {
      await api.post(`/pt/subscriptions/${sub.id}/sessions`);
      onChanged?.();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Failed');
    }
  };
  return (
    <Card>
      <Row style={{ justifyContent: 'space-between' }}>
        <Text style={{ fontWeight: '800', fontSize: 16, color: C.text, flex: 1 }}>
          {sub.package_name} {onMark && sub.member_name ? `· ${sub.member_name}` : ''}
        </Text>
        <Badge status={sub.status === 'active' ? 'active' : sub.status === 'completed' ? 'paid' : 'expired'} label={sub.status} />
      </Row>
      <Text style={{ fontSize: 26, fontWeight: '900', color: C.text }}>
        {sub.sessions_left}
        <Text style={{ fontSize: 14, fontWeight: '600', color: C.muted }}> / {sub.sessions_total} {t('sessionsLeft')}</Text>
      </Text>
      <Muted>
        {sub.trainer_name ? `${sub.trainer_name} · ` : ''}
        {t('validTill')} {niceDate(sub.end_date)}
      </Muted>
      {onMark && sub.status === 'active' ? <Button small kind="ok" title={t('markSession')} onPress={mark} /> : null}
      <ErrorText error={err} />
    </Card>
  );
}
