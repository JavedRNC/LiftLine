import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { C } from '@/components/ui';
import { AuthProvider } from '@/lib/auth';
import { I18nProvider } from '@/lib/i18n';

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <I18nProvider>
        <AuthProvider>
          <StatusBar style="dark" />
          <Stack
            screenOptions={{
              headerTintColor: C.brand,
              headerTitleStyle: { color: C.text },
              contentStyle: { backgroundColor: C.bg },
            }}>
            <Stack.Screen name="index" options={{ headerShown: false }} />
            <Stack.Screen name="login" options={{ headerShown: false }} />
            <Stack.Screen name="change-password" options={{ headerShown: false }} />
            <Stack.Screen name="(member)" options={{ headerShown: false }} />
            <Stack.Screen name="(staff)" options={{ headerShown: false }} />
            <Stack.Screen name="(trainer)" options={{ headerShown: false }} />
            <Stack.Screen name="member/[id]" options={{ title: 'Member' }} />
            <Stack.Screen name="member/new" options={{ title: 'Add member', presentation: 'modal' }} />
            <Stack.Screen name="class/[id]" options={{ title: 'Class' }} />
            <Stack.Screen name="trainee/[id]" options={{ title: 'Member program' }} />
            <Stack.Screen name="invoice/[id]" options={{ title: 'Receipt' }} />
          </Stack>
        </AuthProvider>
      </I18nProvider>
    </SafeAreaProvider>
  );
}
