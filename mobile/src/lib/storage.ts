// Secure key/value storage (Keychain / Keystore). Falls back to memory on web.
import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';

const mem = new Map<string, string>();
const web = Platform.OS === 'web';

export const storage = {
  async get(key: string): Promise<string | null> {
    if (web) return mem.get(key) ?? null;
    try {
      return await SecureStore.getItemAsync(key);
    } catch {
      return null;
    }
  },
  async set(key: string, value: string): Promise<void> {
    if (web) {
      mem.set(key, value);
      return;
    }
    await SecureStore.setItemAsync(key, value);
  },
  async remove(key: string): Promise<void> {
    if (web) {
      mem.delete(key);
      return;
    }
    await SecureStore.deleteItemAsync(key);
  },
};
