import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('react-native', () => ({ Platform: { OS: 'web' } }));
vi.mock('expo-secure-store', () => ({
  setItemAsync: vi.fn(), getItemAsync: vi.fn(), deleteItemAsync: vi.fn(),
}));

import { api, resetApiForTests } from '../src/lib/api';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

describe('API client', () => {
  beforeEach(() => { resetApiForTests(); vi.restoreAllMocks(); });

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

  it('refreshes once after a 401 and repeats the request', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(json({ code: 'sesion_invalida', message: 'Caducada' }, 401))
      .mockResolvedValueOnce(json({ access_token: 'access-2' }))
      .mockResolvedValueOnce(json({ no_leidas: 3 }));
    await expect(api.unreadCount()).resolves.toEqual({ no_leidas: 3 });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(new Headers(fetchMock.mock.calls[2][1]?.headers).get('Authorization')).toBe('Bearer access-2');
  });
});
