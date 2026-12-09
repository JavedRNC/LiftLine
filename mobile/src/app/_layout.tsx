import { BebasNeue_400Regular, useFonts } from '@expo-google-fonts/bebas-neue';
import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { DarkTheme, DefaultTheme, ThemeProvider as NavThemeProvider, Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import * as SplashScreen from 'expo-splash-screen';
import { useEffect, useMemo } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { useTheme } from '@/components/ui';
import { AuthProvider, useAuth } from '@/lib/auth';
import { I18nProvider } from '@/lib/i18n';
import { ThemeProvider } from '@/lib/theme';

function AppStack() {
  const { C, setGymDefault } = useTheme();
  const { gym } = useAuth();
  useEffect(() => setGymDefault(gym?.branding?.theme), [gym, setGymDefault]);
  const nav = useMemo(() => {
    const base = C.dark ? DarkTheme : DefaultTheme;
    return {
      ...base,
      colors: { ...base.colors, primary: C.brand, background: C.bg, card: C.card, text: C.text, border: C.line, notification: C.brand },
    };
  }, [C]);
  return (
    <NavThemeProvider value={nav}>
      <StatusBar style={C.dark ? 'light' : 'dark'} />
      <Stack
        screenOptions={{
          headerTintColor: C.brand,
          headerTitleStyle: { color: C.text, fontWeight: '800' },
          headerStyle: { backgroundColor: C.card },
          headerShadowVisible: false,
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
    </NavThemeProvider>
  );
}

SplashScreen.preventAutoHideAsync().catch(() => {});

export default function RootLayout() {
  // icon fonts load up front so tab icons never draw before their font is ready
  const [fontsLoaded, fontError] = useFonts({ BebasNeue_400Regular, ...MaterialCommunityIcons.font });
  useEffect(() => {
    if (fontsLoaded || fontError) SplashScreen.hideAsync().catch(() => {});
  }, [fontsLoaded, fontError]);
  if (!fontsLoaded && !fontError) return null;
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <I18nProvider>
          <AuthProvider>
            <AppStack />
          </AuthProvider>
        </I18nProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  );
}
