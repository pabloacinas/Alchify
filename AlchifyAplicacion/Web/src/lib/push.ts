import { Platform } from 'react-native';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import Constants from 'expo-constants';

import { api } from '@/lib/api';

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: true }),
});

function base64UrlToBytes(value: string) {
  const padding = '='.repeat((4 - value.length % 4) % 4);
  const base64 = (value + padding).replace(/-/g, '+').replace(/_/g, '/');
  const raw = globalThis.atob(base64);
  return Uint8Array.from([...raw].map((char) => char.charCodeAt(0)));
}

export async function enablePush(): Promise<string> {
  const configuration = await api.pushConfiguration();
  if (Platform.OS === 'web') {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) throw new Error('Este navegador no admite notificaciones push.');
    if (!configuration.vapid_public_key) throw new Error('Falta configurar la clave VAPID pública.');
    const permission = await Notification.requestPermission();
    if (permission !== 'granted') throw new Error('Permiso de notificaciones denegado. Puedes cambiarlo en el navegador.');
    const registration = await navigator.serviceWorker.register('/service-worker.js');
    const subscription = await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: base64UrlToBytes(configuration.vapid_public_key) });
    const json = subscription.toJSON();
    await api.subscribeWeb({ endpoint: subscription.endpoint, keys: json.keys });
    return 'Notificaciones web activadas.';
  }
  if (!Device.isDevice) throw new Error('Las notificaciones nativas requieren un dispositivo físico.');
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('reservas', {
      name: 'Reservas de Alchify',
      importance: Notifications.AndroidImportance.MAX,
      sound: 'default',
      vibrationPattern: [0, 250, 150, 250],
    });
  }
  const current = await Notifications.getPermissionsAsync();
  const permission = current.granted ? current : await Notifications.requestPermissionsAsync();
  if (!permission.granted) throw new Error('Permiso de notificaciones denegado.');
  const projectId = Constants.expoConfig?.extra?.eas?.projectId || Constants.easConfig?.projectId;
  if (!projectId) throw new Error('Falta configurar el projectId de EAS.');
  const token = (await Notifications.getExpoPushTokenAsync({ projectId })).data;
  await api.subscribeExpo(token);
  return 'Notificaciones activadas en este dispositivo.';
}
