import Ionicons from '@expo/vector-icons/Ionicons';
import { Redirect } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';
import { ComponentProps } from 'react';

import { useTheme } from '@/components/ui';
import { homeFor, useAuth } from '@/lib/auth';
import type { Role } from '@/lib/types';

type Icon = ComponentProps<typeof Ionicons>['name'];

/** Tab navigator for one role group; bounces anyone who doesn't belong here. */
export function RoleTabs({ roles, tabs }: { roles: Role[]; tabs: { name: string; title: string; icon: Icon }[] }) {
  const { C } = useTheme();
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
        tabBarStyle: { backgroundColor: C.card, borderTopColor: C.line },
        tabBarLabelStyle: { fontWeight: '700' },
      }}>
      {tabs.map((t) => (
        <Tabs.Screen
          key={t.name}
          name={t.name}
          options={{
            title: t.title,
            tabBarIcon: ({ color, size }) => <Ionicons name={t.icon} color={typeof color === "string" ? color : C.muted} size={size} />,
          }}
        />
      ))}
    </Tabs>
  );
}
