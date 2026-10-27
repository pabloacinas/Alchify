import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';

import type {
  ApiErrorBody,
  AppUser,
  Location,
  NotificationItem,
  Reservation,
  ReservationInput,
  Table,
  TableAvailability,
  TableInput,
  RestaurantSchedule,
  BillingPlan,
  BillingConsumption,
  SettingsInfo,
  RestaurantSettings,
  ContextDocument,
  ContextDocumentDetail,
  MenuTranscription,
  FloorPlan,
  FloorPlanInput,
} from '@/types/api';
import { defaultRestaurant, type RestaurantOption } from '../config/restaurants';
import type { MenuPhoto } from './menu-photo';

const REFRESH_KEY_PREFIX = 'alchify_refresh_token';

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
let nativeRefreshToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
let activeRestaurant = defaultRestaurant;
let restaurantGeneration = 0;

function refreshKey() {
  return `${REFRESH_KEY_PREFIX}:${activeRestaurant.id}`;
}

function apiUrl() {
  return activeRestaurant.apiUrl.replace(/\/$/, '');
}

function clientType() {
  return Platform.OS === 'web' ? 'web' : 'native';
}

function isNgrokApi() {
  const url = apiUrl();
  return url.includes('.ngrok-free.dev') || url.includes('.ngrok.io');
}

export function configureApiRestaurant(restaurant: RestaurantOption) {
  if (activeRestaurant.id === restaurant.id && activeRestaurant.apiUrl === restaurant.apiUrl) return;
  activeRestaurant = restaurant;
  accessToken = null;
  nativeRefreshToken = null;
  refreshing = null;
  restaurantGeneration += 1;
}

// Notifica a la app (auth-context) que la sesión ya no se pudo restaurar,
// para forzar el logout y la redirección a login en lugar de dejar la
// pantalla atascada en un error de "recargar" que nunca se recupera.
let sessionExpiredHandler: (() => void) | null = null;
export function setSessionExpiredHandler(handler: (() => void) | null) {
  sessionExpiredHandler = handler;
}

async function saveRefreshToken(token?: string | null) {
  if (Platform.OS === 'web' || !token) return;
  // Conservamos también el token rotado en memoria. En Android SecureStore
  // puede fallar puntualmente mientras la app sigue abierta; no debemos perder
  // una sesión válida por no poder releer el almacén cifrado unos minutos después.
  nativeRefreshToken = token;
  try {
    await SecureStore.setItemAsync(refreshKey(), token);
  } catch {
    // El acceso ya fue validado por el servidor. No debemos convertir una
    // incidencia puntual del almacén cifrado del dispositivo en un falso
    // error de conexión; la sesión seguirá activa hasta cerrar la app.
    console.warn('No se pudo guardar el token de sesión de Alchify en el dispositivo.');
  }
}

async function readRefreshToken() {
  if (Platform.OS === 'web') return null;
  if (nativeRefreshToken) return nativeRefreshToken;
  try {
    const token = await SecureStore.getItemAsync(refreshKey());
    nativeRefreshToken = token;
    return token;
  } catch {
    console.warn('No se pudo leer el token de sesión de Alchify del dispositivo.');
    return nativeRefreshToken;
  }
}

async function clearRefreshToken() {
  nativeRefreshToken = null;
  if (Platform.OS !== 'web') {
    try {
      await SecureStore.deleteItemAsync(refreshKey());
    } catch {
      console.warn('No se pudo borrar el token de sesión de Alchify del dispositivo.');
    }
  }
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
  const generation = restaurantGeneration;
  const restaurant = activeRestaurant;
  const refreshPromise = (async () => {
    const token = await readRefreshToken();
    const response = await fetch(`${restaurant.apiUrl}/api/v1/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...(restaurant.apiUrl.includes('.ngrok-free.dev') || restaurant.apiUrl.includes('.ngrok.io')
          ? { 'ngrok-skip-browser-warning': '1' }
          : {}),
      },
      body: JSON.stringify({
        ...(token ? { refresh_token: token } : {}),
        client_type: clientType(),
      }),
    });
    if (generation !== restaurantGeneration) return false;
    if (!response.ok) {
      if (response.status === 401) {
        accessToken = null;
        await clearRefreshToken();
        return false;
      }
      throw await parseError(response);
    }
    const data = await response.json();
    accessToken = data.access_token;
    await saveRefreshToken(data.refresh_token);
    return true;
  })().finally(() => {
    if (refreshing === refreshPromise) refreshing = null;
  });
  refreshing = refreshPromise;
  return refreshPromise;
}

async function request<T>(path: string, init: RequestInit = {}, retry = true, binary = false): Promise<T> {
  const generation = restaurantGeneration;
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (isNgrokApi()) headers.set('ngrok-skip-browser-warning', '1');
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  const response = await fetch(`${apiUrl()}${path}`, { ...init, headers, credentials: 'include' });
  if (response.status === 401 && retry) {
    if (await refreshSession()) return request<T>(path, init, false, binary);
    if (generation === restaurantGeneration) sessionExpiredHandler?.();
  }
  if (!response.ok) throw await parseError(response);
  if (generation !== restaurantGeneration) throw new ApiError(409, 'restaurante_cambiado', 'El restaurante activo ha cambiado.');
  if (response.status === 204) return undefined as T;
  if (binary) return response.blob() as Promise<T>;
  return response.json();
}

export const api = {
  floorPlan(locationId: string) {
    return request<FloorPlan>(`/api/v1/ubicaciones/${encodeURIComponent(locationId)}/plano`);
  },
  saveFloorPlan(locationId: string, input: FloorPlanInput, image?: Blob) {
    const form = new FormData();
    form.append('datos', JSON.stringify(input));
    if (image) form.append('imagen', image, 'plano');
    return request<FloorPlan>(`/api/v1/ubicaciones/${encodeURIComponent(locationId)}/plano`, { method: 'PUT', body: form });
  },
  floorBackground(locationId: string, version?: number) {
    const suffix = version === undefined ? '' : `?version=${version}`;
    return request<Blob>(`/api/v1/ubicaciones/${encodeURIComponent(locationId)}/plano/fondo${suffix}`, {}, true, true);
  },
  settings() { return request<SettingsInfo>('/api/v1/ajustes'); },
  automationPolicy() { return request<{ max_people: number; notice_enabled: boolean; notice_minutes: number }>('/api/v1/ajustes/automatizacion'); },
  updateAutomationPolicy(values: { max_people: number; notice_enabled: boolean; notice_minutes: number }, expected: { max_people: number; notice_enabled: boolean; notice_minutes: number }) {
    return request<typeof values>('/api/v1/ajustes/automatizacion', { method: 'PATCH', body: JSON.stringify({ values, expected }) });
  },
  confirmationPolicy() { return request<{ required: boolean }>('/api/v1/ajustes/confirmacion'); },
  updateConfirmationPolicy(required: boolean, expected: boolean) {
    return request<{ required: boolean }>('/api/v1/ajustes/confirmacion', { method: 'PATCH', body: JSON.stringify({ required, expected }) });
  },
  updateRestaurantSettings(values: RestaurantSettings) {
    return request<RestaurantSettings>('/api/v1/ajustes/restaurante', { method: 'PUT', body: JSON.stringify(values) });
  },
  documents() { return request<ContextDocument[]>('/api/v1/documentos'); },
  dailyMenu() { return request<ContextDocumentDetail | null>('/api/v1/ajustes/menu-del-dia'); },
  saveDailyMenu(content: string, version: string | null) {
    return request<ContextDocumentDetail>('/api/v1/ajustes/menu-del-dia', {
      method: 'PUT', body: JSON.stringify({ content, version }),
    });
  },
  transcribeDailyMenu(photo: MenuPhoto) {
    const form = new FormData();
    if (Platform.OS === 'web') {
      if (!photo.file) throw new Error('No se pudo preparar la foto para subirla.');
      form.append('imagen', photo.file, photo.name);
    } else {
      // React Native serializa multipart a partir de la URI local.
      form.append('imagen', { uri: photo.uri, name: photo.name, type: photo.type } as unknown as Blob);
    }
    return request<MenuTranscription>('/api/v1/ajustes/menu-del-dia/transcribir', {
      method: 'POST', body: form,
    });
  },
  document(id: number) { return request<ContextDocumentDetail>(`/api/v1/documentos/${id}`); },
  createDocument(filename: string, content: string) {
    return request<ContextDocumentDetail>('/api/v1/documentos', { method: 'POST', body: JSON.stringify({ filename, content }) });
  },
  updateDocument(id: number, content: string, version: string) {
    return request<ContextDocumentDetail>(`/api/v1/documentos/${id}`, { method: 'PUT', body: JSON.stringify({ content, version }) });
  },
  deleteDocument(id: number, version: string) {
    return request<void>(`/api/v1/documentos/${id}`, { method: 'DELETE', body: JSON.stringify({ version }) });
  },
  async login(username: string, password: string) {
    const data = await request<{
      access_token: string;
      refresh_token?: string | null;
      user: AppUser;
    }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password, client_type: clientType() }),
    }, false);
    accessToken = data.access_token;
    await saveRefreshToken(data.refresh_token);
    return data.user;
  },
  async restore() {
    if (!accessToken && !await refreshSession()) return null;
    return request<AppUser>('/api/v1/auth/me');
  },
  async logout() {
    const token = await readRefreshToken();
    try {
      await request('/api/v1/auth/logout', {
        method: 'POST',
        body: JSON.stringify({
          ...(token ? { refresh_token: token } : {}),
          client_type: clientType(),
        }),
      }, false);
    } finally {
      accessToken = null;
      await clearRefreshToken();
    }
  },
  changePassword(current_password: string, new_password: string) {
    return request('/api/v1/auth/cambiar-password', { method: 'POST', body: JSON.stringify({ current_password, new_password }) });
  },
  billingPlan() { return request<BillingPlan>('/api/v1/cuenta/plan'); },
  cancelBillingPlan() { return request<{effective_at:string;status:'scheduled'|'pending_sync'|'cancelled';operation_id:string|null}>('/api/v1/cuenta/plan/cancelacion',{method:'POST'}); },
  billingConsumption() { return request<BillingConsumption>('/api/v1/cuenta/consumo'); },
  analytics(periodo: import('@/types/api').AnalyticsPeriod, offset = 0) {
    const params = new URLSearchParams({ periodo, offset: String(offset) });
    return request<import('@/types/api').AnalyticsResponse>(`/api/v1/analitica?${params}`);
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
  occupyTables(ubicacionId: string, mesaIds: number[]) {
    return request<Reservation>('/api/v1/reservas/ocupacion', {
      method: 'POST', body: JSON.stringify({ ubicacion_id: ubicacionId, mesa_pks: mesaIds }),
    });
  },
  currentTableAvailability(ubicacionId: string) {
    return request<{ inicio: string; fin: string; fecha_local: string; hora_local: string; mesas: TableAvailability[] }>(
      `/api/v1/disponibilidad/mesas/ahora?${new URLSearchParams({ ubicacion_id: ubicacionId })}`,
    );
  },
  locations() { return request<Location[]>('/api/v1/ubicaciones'); },
  schedule() { return request<RestaurantSchedule>('/api/v1/horario'); },
  tables() { return request<Table[]>('/api/v1/mesas'); },
  createTable(input: TableInput) {
    return request<Table>('/api/v1/mesas', { method: 'POST', body: JSON.stringify(input) });
  },
  acceptRequest(id: number, input?: ReservationInput, version?: string) {
    return request<Reservation>(`/api/v1/solicitudes/${id}/aceptacion`, { method: 'POST', body: JSON.stringify({ reserva: input, version_esperada: version }) });
  },
  rejectRequest(id: number, motivo?: string, version?: string) {
    return request<Reservation>(`/api/v1/solicitudes/${id}/rechazo`, { method: 'POST', body: JSON.stringify({ motivo: motivo || null, version_esperada: version }) });
  },
  tableSettings() { return request<{ numeracion_por_zona: boolean }>('/api/v1/ajustes/mesas'); },
  updateTableSettings(numeracion_por_zona: boolean) {
    return request<{ numeracion_por_zona: boolean }>('/api/v1/ajustes/mesas', { method: 'PATCH', body: JSON.stringify({ numeracion_por_zona }) });
  },
  updateTable(id: number, input: TableInput) {
    return request<Table>(`/api/v1/mesas/por-pk/${id}`, { method: 'PATCH', body: JSON.stringify(input) });
  },
  deleteTable(id: number) {
    return request<void>(`/api/v1/mesas/por-pk/${id}`, { method: 'DELETE' });
  },
  tableAvailability(fecha: string, hora: string, ubicacionId: string, excludeId?: number, soloInstante = false) {
    const params = new URLSearchParams({ fecha, hora, ubicacion_id: ubicacionId });
    if (excludeId) params.set('exclude_reserva_id', String(excludeId));
    if (soloInstante) params.set('solo_instante', 'true');
    return request<{
      inicio: string;
      fin: string;
      fecha_local: string;
      hora_local: string;
      mesas: TableAvailability[];
    }>(`/api/v1/disponibilidad/mesas?${params}`);
  },
  cartaPedidos() { return request<{ items: import('@/types/api').ProductoPedido[] }>('/api/v1/pedidos/carta'); },
  guardarProductoPedido(input: Omit<import('@/types/api').ProductoPedido, 'id'>, id?: number) {
    return request<import('@/types/api').ProductoPedido>(`/api/v1/pedidos/carta${id ? `/${id}` : ''}`, { method: id ? 'PUT' : 'POST', body: JSON.stringify(input) });
  },
  pedido(id: number) { return request<import('@/types/api').Pedido>(`/api/v1/pedidos/${id}`); },
  actuarPedido(id: number, accion: string, version: number) {
    return request<import('@/types/api').Pedido>(`/api/v1/pedidos/${id}/${accion}`, { method: 'POST', body: JSON.stringify({ version }) });
  },
  notifications(cursor?: string | null, tipoGestion?: import('@/types/api').NotificationKind) {
    const params = new URLSearchParams();
    if (cursor) params.set('cursor', cursor);
    if (tipoGestion) params.set('tipo_gestion', tipoGestion);
    return request<{ items: NotificationItem[]; next_cursor: string | null }>(`/api/v1/notificaciones?${params}`);
  },
  unreadCount(tipoGestion?: import('@/types/api').NotificationKind) {
    const params = tipoGestion ? `?tipo_gestion=${tipoGestion}` : '';
    return request<{ no_leidas: number }>(`/api/v1/notificaciones/conteo${params}`);
  },
  markRead(id: number) { return request<void>(`/api/v1/notificaciones/${id}/lectura`, { method: 'POST' }); },
  markAllRead() { return request<{ marcadas: number }>('/api/v1/notificaciones/lectura-todas', { method: 'POST' }); },
  pushConfiguration() { return request<{ enabled: boolean; sound: boolean; vapid_public_key: string }>('/api/v1/notificaciones/configuracion'); },
  updatePushConfiguration(enabled: boolean, sound = true) {
    return request('/api/v1/notificaciones/configuracion', { method: 'PUT', body: JSON.stringify({ enabled, sound }) });
  },
  pushSubscriptionStatus(platform: 'web' | 'expo', endpoint: string) {
    const params = new URLSearchParams({ platform, endpoint });
    return request<{ id: number | null; platform: 'web' | 'expo'; registered: boolean; enabled: boolean }>('/api/v1/notificaciones/suscripciones/estado?' + params.toString());
  },
  unsubscribePush(id: number) {
    return request<void>('/api/v1/notificaciones/suscripciones/' + id, { method: 'DELETE' });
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

export function resetApiForTests() {
  accessToken = null;
  refreshing = null;
  activeRestaurant = defaultRestaurant;
  restaurantGeneration = 0;
}
