import { Stack, router } from 'expo-router';
import Head from 'expo-router/head';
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
      const eventType = response.notification.request.content.data?.event_type;
      const requestEvent = response?.notification.request.content.data?.pendiente === true || ['solicitud', 'aceptacion', 'rechazo'].includes(String(eventType));
      if (reservationId) router.push({ pathname: requestEvent ? '/solicitud' : '/reserva', params: { id: String(reservationId) } });
    });
    Notifications.getLastNotificationResponseAsync().then((response) => {
      const reservationId = response?.notification.request.content.data?.reserva_id;
      const eventType = response?.notification.request.content.data?.event_type;
      const requestEvent = response?.notification.request.content.data?.pendiente === true || ['solicitud', 'aceptacion', 'rechazo'].includes(String(eventType));
      if (reservationId) router.push({ pathname: requestEvent ? '/solicitud' : '/reserva', params: { id: String(reservationId) } });
    });
    return () => subscription.remove();
  }, []);
  return (
    <SafeAreaProvider>
      <AuthProvider>
        <Head>
          <title>Alchify</title>
        </Head>
        <StatusBar style="light" />
        <Stack screenOptions={{ headerShown: false, animation: 'fade' }} />
      </AuthProvider>
    </SafeAreaProvider>
  );
}
