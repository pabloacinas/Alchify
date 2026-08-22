import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';

import type {
  ApiErrorBody,
  Location,
  NotificationItem,
  Reservation,
  ReservationInput,
  TableAvailability,
} from '@/types/api';

const DEFAULT_API_URL = process.env.NODE_ENV === 'development'
  ? 'http://localhost:8080'
  : 'https://api.alchify.co';
const API_URL = (process.env.EXPO_PUBLIC_API_URL || DEFAULT_API_URL).replace(/\/$/, '');
const IS_NGROK_API = API_URL.includes('.ngrok-free.dev') || API_URL.includes('.ngrok.io');
const REFRESH_KEY = 'alchify_refresh_token';

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
  }
}

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

// Notifica a la app (auth-context) que la sesión ya no se pudo restaurar,
// para forzar el logout y la redirección a login en lugar de dejar la
// pantalla atascada en un error de "recargar" que nunca se recupera.
let sessionExpiredHandler: (() => void) | null = null;
export function setSessionExpiredHandler(handler: (() => void) | null) {
  sessionExpiredHandler = handler;
}

async function saveRefreshToken(token?: string | null) {
  if (Platform.OS === 'web' || !token) return;
  await SecureStore.setItemAsync(REFRESH_KEY, token);
}

async function readRefreshToken() {
  return Platform.OS === 'web' ? null : SecureStore.getItemAsync(REFRESH_KEY);
}

async function clearRefreshToken() {
  if (Platform.OS !== 'web') await SecureStore.deleteItemAsync(REFRESH_KEY);
}

async function parseError(response: Response): Promise<ApiError> {
  let body: Partial<ApiErrorBody> = {};
  try {
    body = await response.json();
  } catch {}
  return new ApiError(response.status, body.code || 'error_http', body.message || 'No se pudo completar la operación.', body.details);
}

async function refreshSession(): Promise<boolean> {
  if (refreshing) return refreshing;
  refreshing = (async () => {
    const token = await readRefreshToken();
    const response = await fetch(`${API_URL}/api/v1/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...(IS_NGROK_API ? { 'ngrok-skip-browser-warning': '1' } : {}),
      },
      body: JSON.stringify(token ? { refresh_token: token } : {}),
    });
    if (!response.ok) {
      accessToken = null;
      await clearRefreshToken();
      return false;
    }
    const data = await response.json();
    accessToken = data.access_token;
    await saveRefreshToken(data.refresh_token);
    return true;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (IS_NGROK_API) headers.set('ngrok-skip-browser-warning', '1');
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  const response = await fetch(`${API_URL}${path}`, { ...init, headers, credentials: 'include' });
  if (response.status === 401 && retry) {
    if (await refreshSession()) return request<T>(path, init, false);
    sessionExpiredHandler?.();
  }
  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return response.json();
}

export const api = {
  async login(username: string, password: string) {
    const data = await request<{
      access_token: string;
      refresh_token?: string | null;
      user: { id: number; username: string; active: boolean; avatar_base64?: string | null };
    }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password, client_type: Platform.OS === 'web' ? 'web' : 'native' }),
    }, false);
    accessToken = data.access_token;
    await saveRefreshToken(data.refresh_token);
    return data.user;
  },
  async restore() {
    if (!accessToken && !await refreshSession()) return null;
    return request<{ id: number; username: string; active: boolean; avatar_base64?: string | null }>('/api/v1/auth/me');
  },
  async logout() {
    const token = await readRefreshToken();
    try {
      await request('/api/v1/auth/logout', { method: 'POST', body: JSON.stringify(token ? { refresh_token: token } : {}) }, false);
    } finally {
      accessToken = null;
      await clearRefreshToken();
    }
  },
  changePassword(current_password: string, new_password: string) {
    return request('/api/v1/auth/cambiar-password', { method: 'POST', body: JSON.stringify({ current_password, new_password }) });
  },
  updateAvatar(avatar_base64: string | null) {
    return request<void>('/api/v1/auth/me/avatar', { method: 'PATCH', body: JSON.stringify({ avatar_base64 }) });
  },
  reservations(params: Record<string, string>) {
    return request<{ items: Reservation[]; next_cursor: string | null }>(`/api/v1/reservas?${new URLSearchParams(params)}`);
  },
  reservation(id: number) { return request<Reservation>(`/api/v1/reservas/${id}`); },
  createReservation(input: ReservationInput) {
    return request<Reservation>('/api/v1/reservas', { method: 'POST', body: JSON.stringify(input) });
  },
  updateReservation(id: number, input: Partial<ReservationInput>) {
    return request<Reservation>(`/api/v1/reservas/${id}`, { method: 'PATCH', body: JSON.stringify(input) });
  },
  cancelReservation(id: number, notificar: boolean) {
    return request<Reservation>(`/api/v1/reservas/${id}/cancelacion`, { method: 'POST', body: JSON.stringify({ notificar }) });
  },
  finishReservation(id: number) {
    return request<Reservation>(`/api/v1/reservas/${id}/finalizacion`, { method: 'POST', body: '{}' });
  },
  locations() { return request<Location[]>('/api/v1/ubicaciones'); },
  tableAvailability(fecha: string, hora: string, ubicacionId: string, excludeId?: number) {
    const params = new URLSearchParams({ fecha, hora, ubicacion_id: ubicacionId });
    if (excludeId) params.set('exclude_reserva_id', String(excludeId));
    return request<{ mesas: TableAvailability[] }>(`/api/v1/disponibilidad/mesas?${params}`);
  },
  notifications() { return request<{ items: NotificationItem[]; next_cursor: string | null }>('/api/v1/notificaciones'); },
  unreadCount() { return request<{ no_leidas: number }>('/api/v1/notificaciones/conteo'); },
  markRead(id: number) { return request<void>(`/api/v1/notificaciones/${id}/lectura`, { method: 'POST' }); },
  markAllRead() { return request<{ marcadas: number }>('/api/v1/notificaciones/lectura-todas', { method: 'POST' }); },
  pushConfiguration() { return request<{ enabled: boolean; sound: boolean; vapid_public_key: string }>('/api/v1/notificaciones/configuracion'); },
  updatePushConfiguration(enabled: boolean, sound = true) {
    return request('/api/v1/notificaciones/configuracion', { method: 'PUT', body: JSON.stringify({ enabled, sound }) });
  },
  subscribeWeb(subscription: { endpoint: string; keys?: { p256dh?: string; auth?: string } }) {
    return request('/api/v1/notificaciones/suscripciones', {
      method: 'POST',
      body: JSON.stringify({
        platform: 'web',
        endpoint: subscription.endpoint,
        p256dh: subscription.keys?.p256dh,
        auth: subscription.keys?.auth,
      }),
    });
  },
  subscribeExpo(token: string) {
    return request('/api/v1/notificaciones/suscripciones', {
      method: 'POST',
      body: JSON.stringify({ platform: 'expo', endpoint: token }),
    });
  },
};

export function resetApiForTests() { accessToken = null; }
