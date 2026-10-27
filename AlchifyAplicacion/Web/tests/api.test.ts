import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('react-native', () => ({ Platform: { OS: 'web' } }));
vi.mock('expo-secure-store', () => ({
  setItemAsync: vi.fn(), getItemAsync: vi.fn(), deleteItemAsync: vi.fn(),
}));

import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import { api, configureApiRestaurant, resetApiForTests } from '../src/lib/api';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

describe('API client', () => {
  it('filters notifications and their count by management kind while keeping the default global', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json({ items: [], next_cursor: null }));
    await api.notifications('page-two', 'pedido');
    expect(String(fetchMock.mock.calls[0][0])).toContain('cursor=page-two&tipo_gestion=pedido');
    await api.unreadCount('reserva');
    expect(String(fetchMock.mock.calls[1][0])).toContain('/notificaciones/conteo?tipo_gestion=reserva');
    await api.unreadCount();
    expect(String(fetchMock.mock.calls[2][0])).toMatch(/\/notificaciones\/conteo$/);
  });
  beforeEach(() => { resetApiForTests(); vi.restoreAllMocks(); });

  it('accepts edited requests and manual tables together without a preliminary save', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ id: 42, estado: 'confirmada' }));
    const input = { fecha: '2099-08-20', hora: '14:00', personas: 4, nombre: 'Ana', telefono: '600123456',
      ubicacion_id: '1', modo_asignacion: 'manual' as const, mesa_pks: [7], observaciones: 'Trona', notificar: false };
    await api.acceptRequest(42, input);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toContain('/solicitudes/42/aceptacion');
    expect(fetchMock.mock.calls[0][1]?.method).toBe('POST');
    expect(JSON.parse(fetchMock.mock.calls[0][1]?.body as string)).toEqual({ reserva: input });
  });

  it('rejects a request with only its reason, without saving reservation edits', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ id: 42, estado: 'cancelada' }));
    await api.rejectRequest(42, 'Aforo completo');
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toContain('/solicitudes/42/rechazo');
    expect(JSON.parse(fetchMock.mock.calls[0][1]?.body as string)).toEqual({ motivo: 'Aforo completo' });
  });

  it('cancels the authenticated restaurant without sending tenant or subscription identifiers', async () => {
    const fetchMock=vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(json({access_token:'access-1',user:{id:1,username:'owner',active:true}}))
      .mockResolvedValueOnce(json({status:'scheduled',effective_at:'2026-11-01T00:00:00Z'}));
    await api.login('owner','password');
    await expect(api.cancelBillingPlan()).resolves.toMatchObject({status:'scheduled'});
    const [url,request]=fetchMock.mock.calls[1];
    expect(url).toContain('/cuenta/plan/cancelacion');
    expect(request?.method).toBe('POST');
    expect(new Headers(request?.headers).get('Authorization')).toBe('Bearer access-1');
    expect(request?.body).toBeUndefined();
  });

  it('uploads floor drafts and images with the browser multipart boundary after refreshing', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ code: 'token_expirado', message: 'Caducada' }, 401))
      .mockResolvedValueOnce(json({ access_token: 'fresh' }))
      .mockResolvedValueOnce(json({ version: 4 }));
    const input = { version: 3, ancho: 1600, alto: 1000, posiciones: [{ pk: 1, x: 50, y: 80 }], quitar_fondo: false };
    await api.saveFloorPlan('zone/1', input, new Blob(['image'], { type: 'image/png' }));
    expect(fetchMock.mock.calls[0][0]).toContain('/ubicaciones/zone%2F1/plano');
    const first = fetchMock.mock.calls[0][1];
    const retry = fetchMock.mock.calls[2][1];
    expect(new Headers(first?.headers).has('Content-Type')).toBe(false);
    expect(retry?.body).toBe(first?.body);
    expect(new Headers(retry?.headers).get('Authorization')).toBe('Bearer fresh');
    expect((first?.body as FormData).get('datos')).toBe(JSON.stringify(input));
    expect((first?.body as FormData).get('imagen')).toBeInstanceOf(Blob);
  });

  it('transcribes a menu with authenticated multipart and keeps saving a separate request', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ content: '## Primeros', warnings: [] }))
      .mockResolvedValueOnce(json({ object_path: 'context/menu_del_dia.md' }));
    await api.transcribeDailyMenu({ uri: 'data:image/jpeg;base64,aGVsbG8=', name: 'menu.jpg', type: 'image/jpeg',
      file: new File(['photo'], 'menu.jpg', { type: 'image/jpeg' }) });
    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, upload] = fetchMock.mock.calls[0];
    expect(url).toContain('/ajustes/menu-del-dia/transcribir');
    expect(new Headers(upload?.headers).has('Content-Type')).toBe(false);
    expect((upload?.body as FormData).get('imagen')).toBeInstanceOf(Blob);
    expect(upload?.credentials).toBe('include');
    await api.saveDailyMenu('## Primeros', null);
    expect(fetchMock.mock.calls[1][1]?.body).toBe(JSON.stringify({ content: '## Primeros', version: null }));
  });

  it('downloads private floor images as binary and retains authentication on retry', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ code: 'token_expirado', message: 'Caducada' }, 401))
      .mockResolvedValueOnce(json({ access_token: 'fresh' }))
      .mockResolvedValueOnce(new Response('image bytes', { headers: { 'Content-Type': 'image/png' } }));
    const blob = await api.floorBackground('1');
    expect(await blob.text()).toBe('image bytes');
    expect(blob.type).toBe('image/png');
    expect(new Headers(fetchMock.mock.calls[2][1]?.headers).get('Authorization')).toBe('Bearer fresh');
  });

  it('keeps the access token in memory and sends credentials', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ access_token: 'access-1', user: { id: 1, username: 'alchiburger', active: true } }))
      .mockResolvedValueOnce(json({ items: [], next_cursor: null }));
    await api.login('alchiburger', 'alchiburger');
    await api.reservations({ desde: '2026-08-18', hasta: '2026-08-18' });
    const request = fetchMock.mock.calls[1][1];
    expect(new Headers(request?.headers).get('Authorization')).toBe('Bearer access-1');
    expect(request?.credentials).toBe('include');
  });

  it('keeps a successful native login active when encrypted token storage is unavailable', async () => {
    const nativePlatform = Platform as { OS: string };
    nativePlatform.OS = 'android';
    vi.mocked(SecureStore.setItemAsync).mockRejectedValueOnce(new Error('keystore unavailable'));
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(json({
      access_token: 'access-1',
      refresh_token: 'refresh-1',
      user: { id: 1, username: 'alchiburger', active: true },
    }));

    await expect(api.login('alchiburger', 'password')).resolves.toMatchObject({ username: 'alchiburger' });
    expect(fetchMock.mock.calls[0][1]?.body).toBe(JSON.stringify({
      username: 'alchiburger', password: 'password', client_type: 'native',
    }));
    nativePlatform.OS = 'web';
  });

  it('refreshes once after a 401 and repeats the request', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ code: 'sesion_invalida', message: 'Caducada' }, 401))
      .mockResolvedValueOnce(json({ access_token: 'access-2' }))
      .mockResolvedValueOnce(json({ no_leidas: 3 }));
    await expect(api.unreadCount()).resolves.toEqual({ no_leidas: 3 });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(new Headers(fetchMock.mock.calls[2][1]?.headers).get('Authorization')).toBe('Bearer access-2');
  });

  it('identifies native token refreshes to the backend', async () => {
    const nativePlatform = Platform as { OS: string };
    nativePlatform.OS = 'android';
    vi.mocked(SecureStore.getItemAsync).mockResolvedValueOnce('refresh-1');
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ access_token: 'access-2', refresh_token: 'refresh-2' }))
      .mockResolvedValueOnce(json({ id: 1, username: 'alchiburger', active: true }));

    await api.restore();

    expect(fetchMock.mock.calls[0][0]).toBe('https://alchify-alchi-burger-os6f3lu2qa-no.a.run.app/api/v1/auth/refresh');
    expect(fetchMock.mock.calls[0][1]?.body).toBe(JSON.stringify({ refresh_token: 'refresh-1', client_type: 'native' }));
    nativePlatform.OS = 'web';
  });

  it('keeps refreshing an Android session if SecureStore becomes temporarily unreadable', async () => {
    const nativePlatform = Platform as { OS: string };
    nativePlatform.OS = 'android';
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({
        access_token: 'access-1',
        refresh_token: 'refresh-1',
        user: { id: 1, username: 'alchiburger', active: true },
      }))
      .mockResolvedValueOnce(json({ code: 'token_expirado', message: 'Caducada' }, 401))
      .mockResolvedValueOnce(json({ access_token: 'access-2', refresh_token: 'refresh-2' }))
      .mockResolvedValueOnce(json({ no_leidas: 3 }));

    await api.login('alchiburger', 'password');
    vi.mocked(SecureStore.getItemAsync).mockRejectedValueOnce(new Error('keystore temporarily unavailable'));

    await expect(api.unreadCount()).resolves.toEqual({ no_leidas: 3 });
    expect(fetchMock.mock.calls[2][0]).toBe('https://alchify-alchi-burger-os6f3lu2qa-no.a.run.app/api/v1/auth/refresh');
    expect(fetchMock.mock.calls[2][1]?.body).toBe(JSON.stringify({ refresh_token: 'refresh-1', client_type: 'native' }));
    expect(SecureStore.getItemAsync).not.toHaveBeenCalled();
    nativePlatform.OS = 'web';
  });

  it('does not discard the Android refresh token on a transient refresh server error', async () => {
    const nativePlatform = Platform as { OS: string };
    nativePlatform.OS = 'android';
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({
        access_token: 'access-1',
        refresh_token: 'refresh-1',
        user: { id: 1, username: 'alchiburger', active: true },
      }))
      .mockResolvedValueOnce(json({ code: 'token_expirado', message: 'Caducada' }, 401))
      .mockResolvedValueOnce(json({ code: 'backend_temporal', message: 'Temporal' }, 503));

    await api.login('alchiburger', 'password');
    await expect(api.unreadCount()).rejects.toMatchObject({ status: 503 });
    expect(SecureStore.deleteItemAsync).not.toHaveBeenCalled();
    nativePlatform.OS = 'web';
  });

  it('sends requests to the backend selected for the restaurant', async () => {
    configureApiRestaurant({
      id: 'caprichos-salinas',
      username: 'caprichos-salinas',
      name: 'Caprichos',
      location: 'Salinas',
      apiUrl: 'https://salinas.example.test',
    });
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ access_token: 'salinas-token', user: { id: 2, username: 'caprichos', active: true } }));

    await api.login('caprichos', 'password');

    expect(fetchMock.mock.calls[0][0]).toBe('https://salinas.example.test/api/v1/auth/login');
  });

  it('does not reuse an access token after switching restaurants', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ access_token: 'alchi-token', user: { id: 1, username: 'alchi', active: true } }))
      .mockResolvedValueOnce(json({ items: [], next_cursor: null }));
    await api.login('alchi', 'password');

    configureApiRestaurant({
      id: 'caprichos-oviedo',
      username: 'caprichos-oviedo',
      name: 'Caprichos',
      location: 'Oviedo',
      apiUrl: 'https://oviedo.example.test',
    });
    await api.reservations({ desde: '2026-08-25', hasta: '2026-08-25' });

    expect(fetchMock.mock.calls[1][0]).toContain('https://oviedo.example.test/api/v1/reservas');
    expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get('Authorization')).toBeNull();
  });

  it('can request the exact table occupancy without projecting a reservation window', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(json({ mesas: [] }));

    await api.tableAvailability('2026-08-31', '13:30', 'exterior', undefined, true);

    expect(String(fetchMock.mock.calls[0][0])).toContain('solo_instante=true');
  });
});
