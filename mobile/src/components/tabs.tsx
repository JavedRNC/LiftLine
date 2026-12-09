import Ionicons from '@expo/vector-icons/Ionicons';
import { Redirect } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';
import { ComponentProps } from 'react';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useTheme } from '@/components/ui';
import { homeFor, useAuth } from '@/lib/auth';
import type { Role } from '@/lib/types';

type Icon = ComponentProps<typeof Ionicons>['name'];

/** Tab navigator for one role group; bounces anyone who doesn't belong here. */
export function RoleTabs({ roles, tabs }: { roles: Role[]; tabs: { name: string; title: string; icon: Icon }[] }) {
  const { C } = useTheme();
  // Room for Android's on-screen navigation buttons / the iPhone home bar below the tabs.
  const insets = useSafeAreaInsets();
  const { ready, me } = useAuth();
  if (!ready) return null;
  if (!me) return <Redirect href="/login" />;
  if (me.must_change_password) return <Redirect href="/change-password" />;
  if (!roles.includes(me.role)) return <Redirect href={me.role === 'super_admin' ? '/login' : homeFor(me)} />;
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: C.brand,
        tabBarInactiveTintColor: C.muted,
        tabBarStyle: {
          backgroundColor: C.card,
          borderTopColor: C.line,
          height: 62 + insets.bottom,
          paddingTop: 6,
          paddingBottom: Math.max(insets.bottom, 8),
        },
        tabBarLabelStyle: { fontWeight: '800', fontSize: 11, letterSpacing: 0.3 },
      }}>
      {tabs.map((t) => (
        <Tabs.Screen
          key={t.name}
          name={t.name}
          options={{
            title: t.title,
            tabBarIcon: ({ color, focused }) => (
              <View
                style={{
                  paddingHorizontal: 14,
                  paddingVertical: 3,
                  borderRadius: 999,
                  backgroundColor: focused ? C.brandSoft : 'transparent',
                }}>
                <Ionicons name={t.icon} color={typeof color === 'string' ? color : C.muted} size={22} />
              </View>
            ),
          }}
        />
      ))}
    </Tabs>
  );
}
