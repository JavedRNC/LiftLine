// Gym look & feel: hero banners with barbell artwork, display type, animated rings and
// count-up numbers, springy press feedback with haptics, icon tiles and a check-in celebration.
import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import { ComponentProps, ReactNode, useEffect, useRef, useState } from 'react';
import { Animated, Platform, Pressable, PressableProps, StyleProp, Text, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle, Defs, G, Line, LinearGradient as SvgGradient, Path, Rect, Stop, Text as SvgText } from 'react-native-svg';

import { useThemeCtx } from '@/lib/theme';

export type IconName = ComponentProps<typeof MaterialCommunityIcons>['name'];
export const Icon = MaterialCommunityIcons;

/** Display face: tall condensed athletic caps. Falls back to the system font for Hindi. */
export const DISPLAY = 'BebasNeue_400Regular';

export function tap(kind: 'light' | 'medium' | 'success' | 'warning' = 'light') {
  if (Platform.OS === 'web') return;
  if (kind === 'success') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
  else if (kind === 'warning') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning).catch(() => {});
  else Haptics.impactAsync(kind === 'medium' ? Haptics.ImpactFeedbackStyle.Medium : Haptics.ImpactFeedbackStyle.Light).catch(() => {});
}

/** Animates 0 → target with an ease-out curve (numbers, rings, bars). */
export function useCountUp(target: number, ms = 900) {
  const [v, setV] = useState(0);
  useEffect(() => {
    let raf = 0;
    const t0 = Date.now();
    const step = () => {
      const p = Math.min(1, (Date.now() - t0) / ms);
      setV(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}

/** Pressable that springs down a little and gives a haptic tick. */
export function PressScale({
  children,
  style,
  onPress,
  haptic = 'light',
  disabled,
  ...rest
}: Omit<PressableProps, 'style' | 'children'> & {
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
  haptic?: 'light' | 'medium' | 'success' | false;
}) {
  const [scale] = useState(() => new Animated.Value(1));
  const to = (v: number) => Animated.spring(scale, { toValue: v, useNativeDriver: Platform.OS !== 'web', speed: 40, bounciness: 6 }).start();
  return (
    <Pressable
      {...rest}
      disabled={disabled}
      onPressIn={() => to(0.96)}
      onPressOut={() => to(1)}
      onPress={(e) => {
        if (haptic) tap(haptic);
        onPress?.(e);
      }}>
      <Animated.View style={[style, { transform: [{ scale }] }]}>{children}</Animated.View>
    </Pressable>
  );
}

/** Barbell + plates + speed stripes, drawn in vector so it is crisp on every phone. */
export function GymArt({ color, opacity = 0.3, width = 260, height = 170 }: { color: string; opacity?: number; width?: number; height?: number }) {
  const plate = (x: number, h: number, w: number) => <Rect x={x} y={85 - h / 2} width={w} height={h} rx={3} fill={color} />;
  return (
    <Svg width={width} height={height} viewBox="0 0 260 170" style={{ opacity }}>
      <G rotation={-14} origin="130, 85">
        {/* stripes */}
        {[0, 1, 2, 3, 4].map((i) => (
          <Line key={i} x1={-20 + i * 26} y1={170} x2={60 + i * 26} y2={0} stroke={color} strokeWidth={6} opacity={0.35} />
        ))}
        {/* bar */}
        <Rect x={10} y={81} width={240} height={8} rx={4} fill={color} />
        {/* left plates */}
        {plate(40, 120, 16)}
        {plate(58, 96, 12)}
        {plate(72, 70, 9)}
        <Rect x={83} y={76} width={6} height={18} rx={2} fill={color} />
        {/* right plates */}
        {plate(204, 120, 16)}
        {plate(190, 96, 12)}
        {plate(179, 70, 9)}
        <Rect x={171} y={76} width={6} height={18} rx={2} fill={color} />
      </G>
      <Circle cx={232} cy={28} r={18} stroke={color} strokeWidth={5} fill="none" opacity={0.5} />
      <Circle cx={232} cy={28} r={6} fill={color} opacity={0.5} />
    </Svg>
  );
}

/** Full-bleed dark hero at the top of a screen (draws behind the status bar). */
export function Hero({
  kicker,
  title,
  subtitle,
  right,
  children,
  compact,
}: {
  kicker?: string;
  title: string;
  subtitle?: ReactNode;
  right?: ReactNode;
  children?: ReactNode;
  compact?: boolean;
}) {
  const { C } = useThemeCtx();
  const insets = useSafeAreaInsets();
  return (
    <LinearGradient
      colors={C.hero}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={{ paddingTop: insets.top + (compact ? 14 : 22), paddingHorizontal: 20, paddingBottom: children ? 64 : 30, overflow: 'hidden' }}>
      <View style={{ position: 'absolute', right: -40, top: insets.top - 6 }} pointerEvents="none">
        <GymArt color={C.brand} />
      </View>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <View style={{ flex: 1 }}>
          {kicker ? (
            <Text style={{ color: C.brand, fontWeight: '800', letterSpacing: 2, fontSize: 12, textTransform: 'uppercase' }} numberOfLines={1}>
              {kicker}
            </Text>
          ) : null}
          <Text style={{ color: '#FFFFFF', fontFamily: DISPLAY, fontSize: compact ? 38 : 48, lineHeight: compact ? 42 : 52, marginTop: 2 }} numberOfLines={2}>
            {title}
          </Text>
          {subtitle ? (
            typeof subtitle === 'string' ? (
              <Text style={{ color: 'rgba(255,255,255,0.72)', fontSize: 15, marginTop: 2 }}>{subtitle}</Text>
            ) : (
              subtitle
            )
          ) : null}
        </View>
        {right}
      </View>
      {children ? <View style={{ marginTop: 18 }}>{children}</View> : null}
    </LinearGradient>
  );
}

/** Small glassy pill on a hero. */
export function HeroChip({ icon, text, color }: { icon: IconName; text: string; color: string }) {
  return (
    <View
      style={{
        flexDirection: 'row',
        alignItems: 'center',
        gap: 6,
        backgroundColor: 'rgba(255,255,255,0.1)',
        borderColor: 'rgba(255,255,255,0.16)',
        borderWidth: 1,
        borderRadius: 999,
        paddingHorizontal: 12,
        paddingVertical: 6,
      }}>
      <Icon name={icon} size={16} color={color} />
      <Text style={{ color: '#FFF', fontWeight: '800', fontSize: 13 }}>{text}</Text>
    </View>
  );
}

/** Pulls the first card up so it overlaps the hero (the "app" look). */
export function Lift({ children }: { children: ReactNode }) {
  return <View style={{ marginTop: -46, paddingHorizontal: 16 }}>{children}</View>;
}

/** Animated progress ring with a big number in the middle. */
export function Ring({
  value,
  max,
  size = 120,
  stroke = 12,
  color,
  track,
  label,
  center,
  textColor,
}: {
  value: number;
  max: number;
  size?: number;
  stroke?: number;
  color: string;
  track: string;
  label?: string;
  center?: string | number;
  textColor: string;
}) {
  const p = useCountUp(max > 0 ? Math.max(0, Math.min(1, value / max)) : 0);
  const n = useCountUp(typeof center === 'number' ? center : 0);
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      <Svg width={size} height={size} style={{ position: 'absolute' }}>
        <Circle cx={size / 2} cy={size / 2} r={r} stroke={track} strokeWidth={stroke} fill="none" />
        <Circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          stroke={color}
          strokeWidth={stroke}
          fill="none"
          strokeLinecap="round"
          strokeDasharray={`${c} ${c}`}
          strokeDashoffset={c * (1 - p)}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </Svg>
      <Text style={{ fontFamily: DISPLAY, fontSize: size * 0.34, color: textColor, lineHeight: size * 0.38 }}>
        {typeof center === 'number' ? Math.round(n) : center}
      </Text>
      {label ? <Text style={{ fontSize: Math.max(10, size * 0.1), color: textColor, opacity: 0.7, fontWeight: '700', textTransform: 'uppercase', letterSpacing: 1 }}>{label}</Text> : null}
    </View>
  );
}

/** Big number that counts up. Pass `format` for money etc. */
export function CountUp({ value, format, style }: { value: number; format?: (n: number) => string; style?: object }) {
  const n = useCountUp(value);
  return <Text style={style}>{format ? format(Math.round(n)) : Math.round(n)}</Text>;
}

/** Icon tile for dashboards. */
export function StatTile({
  icon,
  label,
  value,
  format,
  tone,
  onPress,
}: {
  icon: IconName;
  label: string;
  value: number;
  format?: (n: number) => string;
  tone?: string;
  onPress?: () => void;
}) {
  const { C } = useThemeCtx();
  const color = tone ?? C.brand;
  const body = (
    <View
      style={{
        backgroundColor: C.card,
        borderRadius: C.radius,
        padding: 14,
        borderWidth: 1,
        borderColor: C.cardBorder,
        minHeight: 112,
        justifyContent: 'space-between',
      }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
        <View style={{ width: 38, height: 38, borderRadius: 12, backgroundColor: `${color}22`, alignItems: 'center', justifyContent: 'center' }}>
          <Icon name={icon} size={22} color={color} />
        </View>
        {onPress ? <Icon name="chevron-right" size={20} color={C.muted} /> : null}
      </View>
      <View>
        <CountUp value={value} format={format} style={{ fontFamily: DISPLAY, fontSize: 34, color: C.text, lineHeight: 38, marginTop: 8 }} />
        <Text style={{ color: C.muted, fontSize: 13, fontWeight: '600' }} numberOfLines={1}>
          {label}
        </Text>
      </View>
    </View>
  );
  return (
    <View style={{ flexBasis: '47%', flexGrow: 1 }}>
      {onPress ? <PressScale onPress={onPress}>{body}</PressScale> : body}
    </View>
  );
}

/** Round icon shortcut (member home). */
export function QuickAction({ icon, label, onPress }: { icon: IconName; label: string; onPress: () => void }) {
  const { C } = useThemeCtx();
  return (
    <PressScale onPress={onPress} style={{ alignItems: 'center', width: 76 }} accessibilityRole="button" accessibilityLabel={label}>
      <View
        style={{
          width: 58,
          height: 58,
          borderRadius: 20,
          backgroundColor: C.card,
          borderWidth: 1,
          borderColor: C.cardBorder,
          alignItems: 'center',
          justifyContent: 'center',
        }}>
        <Icon name={icon} size={28} color={C.brand} />
      </View>
      <Text style={{ color: C.text, fontSize: 12, fontWeight: '700', marginTop: 6, textAlign: 'center' }} numberOfLines={1}>
        {label}
      </Text>
    </PressScale>
  );
}

/** Tappable row with a round initials avatar (or an icon), title, subtitle and chevron. */
export function PersonRow({
  title,
  sub,
  onPress,
  icon,
  right,
}: {
  title: string;
  sub?: string;
  onPress?: () => void;
  icon?: IconName;
  right?: ReactNode;
}) {
  const { C } = useThemeCtx();
  const initials = title.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? '').join('');
  const body = (
    <View
      style={{
        flexDirection: 'row',
        alignItems: 'center',
        gap: 12,
        backgroundColor: C.card,
        borderRadius: C.radius,
        borderWidth: 1,
        borderColor: C.cardBorder,
        padding: 12,
        marginBottom: 10,
      }}>
      <View style={{ width: 46, height: 46, borderRadius: icon ? 14 : 23, backgroundColor: C.brandSoft, alignItems: 'center', justifyContent: 'center' }}>
        {icon ? <Icon name={icon} size={24} color={C.brand} /> : <Text style={{ fontFamily: DISPLAY, fontSize: 21, color: C.brand }}>{initials}</Text>}
      </View>
      <View style={{ flex: 1 }}>
        <Text style={{ fontWeight: '800', fontSize: 16, color: C.text }} numberOfLines={1}>
          {title}
        </Text>
        {sub ? (
          <Text style={{ color: C.muted, fontSize: 13, marginTop: 1 }} numberOfLines={1}>
            {sub}
          </Text>
        ) : null}
      </View>
      {right}
      {onPress ? <Icon name="chevron-right" size={22} color={C.muted} /> : null}
    </View>
  );
  return onPress ? <PressScale onPress={onPress}>{body}</PressScale> : body;
}

/** Section heading with a brand bar. */
export function Section({ title, right }: { title: string; right?: ReactNode }) {
  const { C } = useThemeCtx();
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', marginTop: 18, marginBottom: 10 }}>
      <View style={{ width: 4, height: 20, borderRadius: 2, backgroundColor: C.brand, marginRight: 8 }} />
      <Text style={{ fontFamily: DISPLAY, fontSize: 24, color: C.text, flex: 1, letterSpacing: 0.5 }}>{title}</Text>
      {right}
    </View>
  );
}

/** Thin animated bar (capacity, badge progress). */
export function Bar({ value, max, color, track, height = 8 }: { value: number; max: number; color: string; track: string; height?: number }) {
  const p = useCountUp(max > 0 ? Math.min(1, value / max) : 0);
  return (
    <View style={{ height, backgroundColor: track, borderRadius: height, overflow: 'hidden' }}>
      <View style={{ height, width: `${p * 100}%`, backgroundColor: color, borderRadius: height }} />
    </View>
  );
}

/** Full-screen "you're in" moment after a successful check-in. Tap anywhere to close. */
export function Celebrate({ title, subtitle, ok = true, onDone }: { title: string; subtitle?: string; ok?: boolean; onDone: () => void }) {
  const { C } = useThemeCtx();
  const [pop] = useState(() => new Animated.Value(0));
  const done = useRef(onDone);
  useEffect(() => {
    done.current = onDone;
  }, [onDone]);
  useEffect(() => {
    tap(ok ? 'success' : 'warning');
    Animated.spring(pop, { toValue: 1, useNativeDriver: Platform.OS !== 'web', speed: 12, bounciness: 14 }).start();
    const t = setTimeout(() => done.current(), ok ? 2600 : 3600);
    return () => clearTimeout(t);
  }, [ok, pop]);
  const color = ok ? C.ok : C.bad;
  return (
    <Pressable onPress={onDone} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, zIndex: 50 }}>
      <LinearGradient colors={C.hero} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 28 }}>
        <View style={{ position: 'absolute', bottom: 40, opacity: 0.6 }} pointerEvents="none">
          <GymArt color={color} width={360} height={230} opacity={0.18} />
        </View>
        <Animated.View
          style={{
            width: 150,
            height: 150,
            borderRadius: 75,
            backgroundColor: color,
            alignItems: 'center',
            justifyContent: 'center',
            transform: [{ scale: pop }],
          }}>
          <Icon name={ok ? 'check-bold' : 'close-thick'} size={86} color={C.dark ? C.bg : '#FFF'} />
        </Animated.View>
        <Text style={{ color: '#FFF', fontFamily: DISPLAY, fontSize: 46, marginTop: 26, textAlign: 'center' }}>{title}</Text>
        {subtitle ? <Text style={{ color: 'rgba(255,255,255,0.8)', fontSize: 17, fontWeight: '700', textAlign: 'center', marginTop: 6 }}>{subtitle}</Text> : null}
        <Text style={{ color: 'rgba(255,255,255,0.5)', marginTop: 30 }}>Tap to continue</Text>
      </LinearGradient>
    </Pressable>
  );
}

/** Smooth weight line chart with gradient fill. */
export function LineChart({ points, color, text, muted, width = 320, height = 150 }: { points: { label: string; value: number }[]; color: string; text: string; muted: string; width?: number; height?: number }) {
  const prog = useCountUp(1, 1100);
  if (points.length < 2) return null;
  const vs = points.map((p) => p.value);
  const min = Math.min(...vs) - 0.5;
  const max = Math.max(...vs) + 0.5;
  const pad = 14;
  const x = (i: number) => pad + (i * (width - pad * 2)) / (points.length - 1);
  const y = (v: number) => pad + (1 - (v - min) / (max - min)) * (height - pad * 2 - 18);
  const shown = Math.max(2, Math.ceil(points.length * prog));
  const pts = points.slice(0, shown);
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(' ');
  const area = `${d} L${x(pts.length - 1)},${height - 18} L${x(0)},${height - 18} Z`;
  return (
    <Svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`}>
      <Defs>
        <SvgGradient id="fill" x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor={color} stopOpacity={0.35} />
          <Stop offset="1" stopColor={color} stopOpacity={0} />
        </SvgGradient>
      </Defs>
      <Path d={area} fill="url(#fill)" />
      <Path d={d} stroke={color} strokeWidth={3} fill="none" strokeLinejoin="round" strokeLinecap="round" />
      {pts.map((p, i) => (
        <G key={i}>
          <Circle cx={x(i)} cy={y(p.value)} r={i === pts.length - 1 ? 6 : 3.5} fill={i === pts.length - 1 ? color : text} stroke={color} strokeWidth={2} />
        </G>
      ))}
      {points.map((p, i) =>
        i === 0 || i === points.length - 1 ? (
          <SvgLabel key={`l${i}`} x={x(i)} y={height - 3} text={p.label} color={muted} anchor={i === 0 ? 'start' : 'end'} />
        ) : null,
      )}
    </Svg>
  );
}

function SvgLabel({ x, y, text, color, anchor }: { x: number; y: number; text: string; color: string; anchor: 'start' | 'end' }) {
  return (
    <SvgText x={x} y={y} fill={color} fontSize={11} fontWeight="600" textAnchor={anchor}>
      {text}
    </SvgText>
  );
}

const KEYWORDS: [RegExp, IconName][] = [
  [/yoga|stretch|mobility/i, 'yoga'],
  [/zumba|dance|aerobic/i, 'music'],
  [/spin|cycl|bike/i, 'bike'],
  [/hiit|circuit|cross|blast|tabata/i, 'lightning-bolt'],
  [/box|kick|mma/i, 'boxing-glove'],
  [/run|tread|cardio|jog/i, 'run-fast'],
  [/swim/i, 'swim'],
  [/squat|leg|lunge|calf/i, 'human-handsdown'],
  [/dead ?lift|row|pull|lat|back/i, 'weight'],
  [/curl|bicep|tricep|arm/i, 'arm-flex'],
  [/bench|press|chest|fly|push/i, 'weight-lifter'],
  [/plank|crunch|abs|core/i, 'human'],
  [/kettle/i, 'kettlebell'],
];

/** Pick an icon from a class or exercise name. */
export function iconFor(name: string, fallback: IconName = 'dumbbell'): IconName {
  return KEYWORDS.find(([re]) => re.test(name))?.[1] ?? fallback;
}
