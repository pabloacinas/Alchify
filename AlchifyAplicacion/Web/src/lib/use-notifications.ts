import { useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';

import { api } from '@/lib/api';
import { mergeNotifications } from '@/lib/notifications';
import type { NotificationItem, NotificationKind } from '@/types/api';

export function useNotifications() {
  const [kind, setKind] = useState<NotificationKind>();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [unread, setUnread] = useState(0);
  const [totalUnread, setTotalUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [paging, setPaging] = useState(false);
  const [error, setError] = useState('');
  const generation = useRef(0);
  const request = useRef(0);
  const pagingLock = useRef(false);
  const expanded = useRef(false);

  const load = useCallback(async (quiet = false) => {
    const scope = generation.current;
    const sequence = ++request.current;
    pagingLock.current = false;
    setPaging(false);
    if (!quiet) setLoading(true);
    const globalCount = api.unreadCount();
    const [list, global, filtered] = await Promise.allSettled([
      api.notifications(null, kind), globalCount, kind ? api.unreadCount(kind) : globalCount,
    ]);
    if (scope !== generation.current || sequence !== request.current) return;
    if (list.status === 'fulfilled') {
      const result = list.value;
      setItems(current => mergeNotifications(quiet && expanded.current ? current : [], result.items));
      if (!quiet || !expanded.current) setNextCursor(result.next_cursor);
      setError('');
    } else {
      setError(list.reason instanceof Error ? list.reason.message : 'No se pudieron cargar los avisos.');
    }
    if (global.status === 'fulfilled') setTotalUnread(global.value.no_leidas);
    if (filtered.status === 'fulfilled') setUnread(filtered.value.no_leidas);
    setLoading(false);
  }, [kind]);

  useFocusEffect(useCallback(() => {
    generation.current += 1;
    void load();
    const timer = setInterval(() => void load(true), 30000);
    return () => { clearInterval(timer); generation.current += 1; request.current += 1; };
  }, [load]));

  function selectKind(value?: NotificationKind) {
    if (value === kind) return;
    generation.current += 1;
    request.current += 1;
    expanded.current = false;
    pagingLock.current = false;
    setItems([]);
    setNextCursor(null);
    setUnread(0);
    setPaging(false);
    setLoading(true);
    setError('');
    setKind(value);
  }

  async function more() {
    if (!nextCursor || pagingLock.current) return;
    const scope = generation.current;
    const sequence = ++request.current;
    pagingLock.current = true;
    setPaging(true);
    try {
      const result = await api.notifications(nextCursor, kind);
      if (scope !== generation.current || sequence !== request.current) return;
      expanded.current = true;
      setItems(current => mergeNotifications(current, result.items));
      setNextCursor(result.next_cursor);
      setError('');
    } catch (reason) {
      if (scope === generation.current && sequence === request.current) {
        setError(reason instanceof Error ? reason.message : 'No se pudieron cargar más avisos.');
      }
    } finally {
      if (scope === generation.current && sequence === request.current) {
        pagingLock.current = false;
        setPaging(false);
      }
    }
  }

  async function markRead(item: NotificationItem) {
    if (item.leida) return;
    const scope = generation.current;
    request.current += 1;
    await api.markRead(item.id);
    if (scope !== generation.current) return;
    request.current += 1;
    setItems(current => current.map(value => value.id === item.id ? { ...value, leida: true } : value));
    await load(true);
  }

  async function markAll() {
    const scope = generation.current;
    try {
      await api.markAllRead();
      if (scope === generation.current) await load(true);
    } catch (reason) {
      if (scope === generation.current) setError(reason instanceof Error ? reason.message : 'No se pudieron marcar los avisos.');
    }
  }

  return { kind, selectKind, items, nextCursor, unread, totalUnread, loading, paging, error, load, more, markRead, markAll };
}
