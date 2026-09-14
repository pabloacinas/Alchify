import { Platform } from 'react-native';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import Constants from 'expo-constants';

import { api } from '@/lib/api';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

type PushPlatform = 'web' | 'expo';

type PushDescriptor = {
  platform: PushPlatform;
  endpoint: string;
  browserSubscription?: PushSubscription;
};

export type PushDeviceState = {
  supported: boolean;
  permission: 'granted' | 'denied' | 'undetermined';
  registered: boolean;
  enabled: boolean;
};

function base64UrlToBytes(value: string) {
  const padding = '='.repeat((4 - value.length % 4) % 4);
  const base64 = (value + padding).replace(/-/g, '+').replace(/_/g, '/');
  const raw = globalThis.atob(base64);
  return Uint8Array.from([...raw].map((char) => char.charCodeAt(0)));
}

function easProjectId() {
  return Constants.expoConfig?.extra?.eas?.projectId || Constants.easConfig?.projectId;
}

function pushError(error: unknown): Error {
  const message = error instanceof Error ? error.message : String(error || '');
  if (/Firebase Messaging|DefaultFirebaseApp|googleServicesFile/i.test(message)) {
    return new Error('Las notificaciones push no están configuradas en esta versión de Android.');
  }
  return error instanceof Error
    ? error
    : new Error('No se pudo consultar la configuración de notificaciones.');
}

async function getExpoPushToken(projectId: string) {
  try {
    return (await Notifications.getExpoPushTokenAsync({ projectId })).data;
  } catch (error) {
    throw pushError(error);
  }
}

async function currentDescriptor(): Promise<PushDescriptor | null> {
  if (Platform.OS === 'web') {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) return null;
    const registration = await navigator.serviceWorker.getRegistration('/service-worker.js');
    if (!registration) return null;
    const subscription = await registration.pushManager.getSubscription();
    if (!subscription) return null;
    return { platform: 'web', endpoint: subscription.endpoint, browserSubscription: subscription };
  }

  if (!Device.isDevice) return null;
  const permission = await Notifications.getPermissionsAsync();
  if (!permission.granted) return null;
  const projectId = easProjectId();
  if (!projectId) throw new Error('Falta configurar el projectId de EAS.');
  const endpoint = await getExpoPushToken(projectId);
  return { platform: 'expo', endpoint };
}

export async function getPushDeviceState(): Promise<PushDeviceState> {
  if (Platform.OS === 'web') {
    if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
      return { supported: false, permission: 'denied', registered: false, enabled: false };
    }
    const permission = Notification.permission;
    if (permission !== 'granted') {
      return { supported: true, permission: permission === 'denied' ? 'denied' : 'undetermined', registered: false, enabled: false };
    }
  } else {
    if (!Device.isDevice) {
      return { supported: false, permission: 'denied', registered: false, enabled: false };
    }
    const permission = await Notifications.getPermissionsAsync();
    if (!permission.granted) {
      return {
        supported: true,
        permission: permission.status === 'denied' ? 'denied' : 'undetermined',
        registered: false,
        enabled: false,
      };
    }
  }

  const descriptor = await currentDescriptor();
  if (!descriptor) {
    return { supported: true, permission: 'granted', registered: false, enabled: false };
  }
  const status = await api.pushSubscriptionStatus(descriptor.platform, descriptor.endpoint);
  return {
    supported: true,
    permission: 'granted',
    registered: status.registered,
    enabled: status.enabled,
  };
}

export async function enablePush(): Promise<string> {
  const configuration = await api.pushConfiguration();
  if (Platform.OS === 'web') {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
      throw new Error('Este navegador no admite notificaciones push.');
    }
    if (!configuration.vapid_public_key) throw new Error('Falta configurar la clave VAPID pública.');
    const permission = await Notification.requestPermission();
    if (permission !== 'granted') {
      throw new Error('Permiso de notificaciones denegado. Puedes cambiarlo en el navegador.');
    }
    const registration = await navigator.serviceWorker.register('/service-worker.js');
    let subscription = await registration.pushManager.getSubscription();
    if (!subscription) {
      subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: base64UrlToBytes(configuration.vapid_public_key),
      });
    }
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
  const projectId = easProjectId();
  if (!projectId) throw new Error('Falta configurar el projectId de EAS.');
  const token = await getExpoPushToken(projectId);
  await api.subscribeExpo(token);
  return 'Notificaciones activadas en este dispositivo.';
}

export async function disablePush(): Promise<string> {
  const descriptor = await currentDescriptor();
  if (!descriptor) return 'Las notificaciones ya estaban pausadas en este dispositivo.';
  const status = await api.pushSubscriptionStatus(descriptor.platform, descriptor.endpoint);
  if (status.id) await api.unsubscribePush(status.id);
  if (descriptor.browserSubscription) await descriptor.browserSubscription.unsubscribe();
  return 'Notificaciones pausadas en este dispositivo.';
}
