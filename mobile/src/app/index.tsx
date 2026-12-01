import { Redirect } from 'expo-router';
import { View } from 'react-native';

import { Loading } from '@/components/ui';
import { homeFor, useAuth } from '@/lib/auth';

/** Entry: send the user to login, password change, or their role's home. */
export default function Index() {
  const { ready, me } = useAuth();
  if (!ready) {
    return (
      <View style={{ flex: 1, justifyContent: 'center' }}>
        <Loading />
      </View>
    );
  }
  if (!me) return <Redirect href="/login" />;
  if (me.must_change_password) return <Redirect href="/change-password" />;
  if (me.role === 'super_admin') return <Redirect href="/login" />;
  return <Redirect href={homeFor(me)} />;
}
