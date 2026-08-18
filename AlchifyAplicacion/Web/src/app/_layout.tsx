import { Stack, router } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import * as Notifications from 'expo-notifications';
import { useEffect } from 'react';
import { Platform } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { AuthProvider } from '@/auth/auth-context';
import '@/global.css';

export default function RootLayout() {
  useEffect(() => {
    if (Platform.OS === 'web') return;
    const subscription = Notifications.addNotificationResponseReceivedListener((response) => {
      const reservationId = response.notification.request.content.data?.reserva_id;
      if (reservationId) router.push({ pathname: '/reserva', params: { id: String(reservationId) } });
    });
    Notifications.getLastNotificationResponseAsync().then((response) => {
      const reservationId = response?.notification.request.content.data?.reserva_id;
      if (reservationId) router.push({ pathname: '/reserva', params: { id: String(reservationId) } });
    });
    return () => subscription.remove();
  }, []);
  return (
    <SafeAreaProvider>
      <AuthProvider>
        <StatusBar style="light" />
        <Stack screenOptions={{ headerShown: false, animation: 'fade' }} />
      </AuthProvider>
    </SafeAreaProvider>
  );
}
