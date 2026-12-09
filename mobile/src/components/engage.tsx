import { LinearGradient } from 'expo-linear-gradient';
import * as Sharing from 'expo-sharing';
import { ComponentRef, useRef, useState } from 'react';
import { Image, Platform, Share, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { captureRef } from 'react-native-view-shot';

import { Bar, DISPLAY, GymArt, Icon, IconName, Ring, Section, StatTile } from '@/components/gym';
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
  const headFg = card.branding.primary_color ? '#FFF' : C.onBrand;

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
        <LinearGradient
          colors={live ? C.hero : ['#450A0A', '#B91C1C']}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={{ paddingVertical: 14, paddingHorizontal: 16, overflow: 'hidden' }}>
          <View style={{ position: 'absolute', right: -30, top: -50 }} pointerEvents="none">
            <GymArt color={brand} opacity={0.35} width={200} height={130} />
          </View>
          <Row style={{ justifyContent: 'space-between' }}>
            <View style={{ flex: 1 }}>
              <Text style={{ color: brand, fontWeight: '800', fontSize: 10, letterSpacing: 2 }}>MEMBER PASS</Text>
              <Text style={{ color: '#FFF', fontFamily: DISPLAY, fontSize: 24, lineHeight: 26 }} numberOfLines={1}>
                {card.gym_name}
              </Text>
            </View>
            <View style={{ backgroundColor: live ? brand : '#FFF', borderRadius: 8, paddingHorizontal: 8, paddingVertical: 3 }}>
              <Text style={{ color: live ? headFg : '#B91C1C', fontWeight: '900', fontSize: 12 }}>{live ? card.member_no : t('expiredCard')}</Text>
            </View>
          </Row>
        </LinearGradient>
        <Row style={{ padding: 16, gap: 14, alignItems: 'flex-start' }}>
          <View style={{ flex: 1 }}>
            {card.photo_url ? (
              <Image source={{ uri: card.photo_url }} style={{ width: 64, height: 64, borderRadius: 32, marginBottom: 8 }} />
            ) : (
              <View style={{ width: 64, height: 64, borderRadius: 32, backgroundColor: `${brand}1F`, alignItems: 'center', justifyContent: 'center', marginBottom: 8 }}>
                <Text style={{ fontSize: 22, fontWeight: '900', color: brand }}>{initials(card.name)}</Text>
              </View>
            )}
            <Text style={{ fontFamily: DISPLAY, fontSize: 28, lineHeight: 30, color: '#111827' }}>{card.name}</Text>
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
    <Row style={{ gap: 6, marginBottom: 8 }}>
      <Icon name="fire" size={20} color="#F97316" />
      <Text style={{ fontSize: 16, fontWeight: '800', color: C.text }}>
        {stats.current_streak} {t('streak')}
      </Text>
    </Row>
  );
}

const BADGE_ICON: Record<string, IconName> = {
  first_visit: 'party-popper', visits_10: 'arm-flex', visits_25: 'weight-lifter', visits_50: 'medal',
  visits_100: 'trophy-variant', visits_250: 'trophy', streak_7: 'fire', streak_30: 'lightning-bolt',
  early_bird: 'weather-sunset-up', regular: 'calendar-check',
};

export function StatsCard({ stats }: { stats: Stats }) {
  const { C } = useTheme();
  const { t } = useI18n();
  const nb = stats.next_badge;
  const items: [IconName, string, number, string][] = [
    ['dumbbell', t('visits'), stats.total_visits, C.brand],
    ['calendar-month', t('thisMonth'), stats.visits_this_month, C.info],
    ['fire', t('streak'), stats.current_streak, '#F97316'],
    ['crown', t('longest'), stats.longest_streak, C.warn],
  ];
  return (
    <>
      <Row style={{ flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
        {items.map(([icon, label, v, color]) => (
          <StatTile key={label} icon={icon} label={label} value={v} tone={color} />
        ))}
      </Row>
      <Section title={t('badges')} />
      <Card>
        {stats.badges.length ? (
          <Row style={{ flexWrap: 'wrap', gap: 14, justifyContent: 'flex-start' }}>
            {stats.badges.map((b) => (
              <View key={b.key} style={{ width: 72, alignItems: 'center' }}>
                <LinearGradient
                  colors={[C.brand, C.brandDark]}
                  style={{ width: 58, height: 58, borderRadius: 29, alignItems: 'center', justifyContent: 'center', borderWidth: 3, borderColor: C.brandSoft }}>
                  <Icon name={BADGE_ICON[b.key] ?? 'medal'} size={28} color={C.onBrand} />
                </LinearGradient>
                <Text style={{ color: C.text, fontSize: 11, fontWeight: '700', textAlign: 'center', marginTop: 4 }} numberOfLines={2}>
                  {b.title}
                </Text>
              </View>
            ))}
          </Row>
        ) : (
          <Muted>{t('firstBadgeHint')}</Muted>
        )}
        {nb ? (
          <View style={{ marginTop: 14, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <View style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: C.line, alignItems: 'center', justifyContent: 'center' }}>
              <Icon name="lock" size={20} color={C.muted} />
            </View>
            <View style={{ flex: 1 }}>
              <Row style={{ justifyContent: 'space-between' }}>
                <Text style={{ color: C.text, fontWeight: '800' }}>{nb.title}</Text>
                <Muted>
                  {nb.progress}/{nb.target}
                </Muted>
              </Row>
              <View style={{ marginTop: 6 }}>
                <Bar value={nb.progress} max={nb.target} color={C.brand} track={C.line} />
              </View>
            </View>
          </View>
        ) : null}
      </Card>
    </>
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
      <Row style={{ gap: 16, marginTop: 8 }}>
        <Ring value={sub.sessions_left} max={sub.sessions_total} center={sub.sessions_left} label={`of ${sub.sessions_total}`} size={92} stroke={9} color={C.brand} track={C.line} textColor={C.text} />
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={{ color: C.text, fontWeight: '800' }}>{t('sessionsLeft')}</Text>
          {sub.trainer_name ? (
            <Row style={{ gap: 6 }}>
              <Icon name="whistle" size={16} color={C.muted} />
              <Muted>{sub.trainer_name}</Muted>
            </Row>
          ) : null}
          <Row style={{ gap: 6 }}>
            <Icon name="calendar-clock" size={16} color={C.muted} />
            <Muted>
              {t('validTill')} {niceDate(sub.end_date)}
            </Muted>
          </Row>
        </View>
      </Row>
      {onMark && sub.status === 'active' ? <Button small kind="ok" title={t('markSession')} onPress={mark} /> : null}
      <ErrorText error={err} />
    </Card>
  );
}
