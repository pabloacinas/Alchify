// @vitest-environment jsdom
import { act, cleanup, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { NotificationItem } from '../src/types/api';
import { deferred, notice } from './notification-fixtures';

const mocks = vi.hoisted(() => ({ list: vi.fn(), count: vi.fn(), read: vi.fn(), all: vi.fn() }));
vi.mock('expo-router', async () => {
  const { useEffect } = await import('react');
  return { useFocusEffect: (callback: () => void) => useEffect(callback, [callback]) };
});
vi.mock('../src/lib/api', () => ({ api: { notifications: mocks.list, unreadCount: mocks.count, markRead: mocks.read, markAllRead: mocks.all } }));
import { useNotifications } from '../src/lib/use-notifications';
import { mergeNotifications, notificationKey } from '../src/lib/notifications';

type Page = { items: NotificationItem[]; next_cursor: string | null };
const page = (items = [notice()], cursor: string | null = null): Page => ({ items, next_cursor: cursor });
const updated = () => notice({ id: 12, tipo: 'aceptacion', creada_en: '2026-10-27T13:00:00Z',
  entidad_actual: { tipo: 'pedido', id: 7, estado: 'en_preparacion', version: 2, acciones: ['listo'] } });

beforeEach(() => {
  vi.resetAllMocks();
  mocks.list.mockResolvedValue(page());
  mocks.count.mockImplementation((kind?: string) => Promise.resolve({ no_leidas: kind === 'pedido' ? 2 : 8 }));
  mocks.read.mockResolvedValue(undefined);
  mocks.all.mockResolvedValue({ marcadas: 8 });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it('merges by order identity and version, preserving every reservation event and read receipt', () => {
  const reservation = notice({ id: 20, pedido_id: null, reserva_id: 4 });
  const old = notice();
  const current = updated();
  const merged = mergeNotifications([old, reservation], [current, { ...reservation, id: 21 }]);
  expect(merged).toHaveLength(3);
  expect(merged.find(item => item.pedido_id === 7)?.id).toBe(12);
  expect(notificationKey(old)).toBe(notificationKey(current));
  expect(mergeNotifications(merged, [old])).toEqual(merged);
  expect(mergeNotifications([{ ...current, leida: true }], [current])[0].leida).toBe(true);
  expect(mergeNotifications([{ ...old, leida: true }], [current])[0].leida).toBe(false);
});

it('uses total counts independent of the first page and filters on the server', async () => {
  const { result } = renderHook(useNotifications);
  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(result.current.items).toHaveLength(1);
  expect(result.current.totalUnread).toBe(8);
  expect(result.current.unread).toBe(8);
  act(() => result.current.selectKind('pedido'));
  await waitFor(() => expect(result.current.loading).toBe(false));
  expect(mocks.list).toHaveBeenLastCalledWith(null, 'pedido');
  expect(result.current.unread).toBe(2);
  expect(result.current.totalUnread).toBe(8);
});

it('discards an old filter response including its counters', async () => {
  const pending = deferred<Page>();
  mocks.list.mockReturnValueOnce(pending.promise);
  const { result } = renderHook(useNotifications);
  act(() => result.current.selectKind('reserva'));
  mocks.list.mockResolvedValue(page([]));
  await act(async () => {});
  expect(result.current.kind).toBe('reserva');
  await act(async () => { pending.resolve(page([notice({ id: 99 })])); });
  expect(result.current.items.some(item => item.id === 99)).toBe(false);
});

it('replaces an order in loaded pages and keeps older rows on a quiet refresh', async () => {
  mocks.list.mockResolvedValueOnce(page([notice()], 'next'));
  const { result } = renderHook(useNotifications);
  await waitFor(() => expect(result.current.loading).toBe(false));
  const older = notice({ id: 4, pedido_id: 9, creada_en: '2026-10-26T12:00:00Z' });
  mocks.list.mockResolvedValueOnce(page([notice(), older]));
  await act(async () => { await result.current.more(); });
  expect(result.current.items).toHaveLength(2);
  mocks.list.mockResolvedValueOnce(page([updated()], 'new-next'));
  await act(async () => { await result.current.load(true); });
  expect(result.current.items.map(item => item.id)).toEqual([12, 4]);
  expect(result.current.nextCursor).toBeNull();
});

it('ignores a late page after a more recent refresh and prevents double pagination', async () => {
  mocks.list.mockResolvedValueOnce(page([notice()], 'next'));
  const { result } = renderHook(useNotifications);
  await waitFor(() => expect(result.current.loading).toBe(false));
  const pending = deferred<Page>();
  mocks.list.mockReturnValueOnce(pending.promise);
  let more!: Promise<void>;
  act(() => { more = result.current.more(); void result.current.more(); });
  expect(mocks.list).toHaveBeenCalledTimes(2);
  mocks.list.mockResolvedValueOnce(page([updated()]));
  await act(async () => { await result.current.load(true); });
  await act(async () => { pending.resolve(page([notice()])); await more; });
  expect(result.current.items[0].id).toBe(12);
  expect(result.current.paging).toBe(false);
});

it('reads the opened event without marking a concurrent update as read', async () => {
  const { result } = renderHook(useNotifications);
  await waitFor(() => expect(result.current.loading).toBe(false));
  const opened = result.current.items[0];
  const pending = deferred<void>();
  mocks.read.mockReturnValueOnce(pending.promise);
  let reading!: Promise<void>;
  act(() => { reading = result.current.markRead(opened); });
  mocks.list.mockResolvedValue(page([updated()]));
  await act(async () => { pending.resolve(); await reading; });
  expect(mocks.read).toHaveBeenCalledWith(10);
  expect(result.current.items[0].id).toBe(12);
  expect(result.current.items[0].leida).toBe(false);
});

it('marks all types globally from a filtered view and reloads counts', async () => {
  const { result } = renderHook(useNotifications);
  await waitFor(() => expect(result.current.loading).toBe(false));
  act(() => result.current.selectKind('pedido'));
  await waitFor(() => expect(result.current.loading).toBe(false));
  mocks.count.mockResolvedValue({ no_leidas: 0 });
  mocks.list.mockResolvedValue(page([notice({ leida: true })]));
  await act(async () => { await result.current.markAll(); });
  expect(mocks.all).toHaveBeenCalledExactlyOnceWith();
  expect(result.current.unread).toBe(0);
  expect(result.current.totalUnread).toBe(0);
});

it('keeps loaded data when a refresh fails', async () => {
  const { result } = renderHook(useNotifications);
  await waitFor(() => expect(result.current.loading).toBe(false));
  mocks.list.mockRejectedValueOnce(new Error('Sin conexión'));
  await act(async () => { await result.current.load(true); });
  expect(result.current.items).toHaveLength(1);
  expect(result.current.error).toBe('Sin conexión');
});
