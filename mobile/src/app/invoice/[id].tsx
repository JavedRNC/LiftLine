import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';
import { WebView } from 'react-native-webview';

import { ErrorText, Loading } from '@/components/ui';
import { requestHtml } from '@/lib/api';

/** Invoices need the auth header, so fetch the HTML and render it locally. */
export default function Invoice() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [html, setHtml] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    requestHtml(`/payments/${id}/invoice`).then(setHtml).catch((e: Error) => setErr(e.message));
  }, [id]);
  if (err) return <ErrorText error={err} />;
  if (!html) return <Loading />;
  return (
    <View style={{ flex: 1 }}>
      <WebView originWhitelist={['about:blank']} source={{ html }} javaScriptEnabled={false} />
    </View>
  );
}
