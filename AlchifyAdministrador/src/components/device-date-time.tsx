'use client';

import { useSyncExternalStore } from 'react';
import { formatDateTime } from '@/lib/formatters';

const subscribe = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;

/** Stable SSR output, then the device's time zone after hydration. */
export function DeviceDateTime({ value }: { value: string }) {
  const mounted = useSyncExternalStore(subscribe, clientSnapshot, serverSnapshot);
  const iso = new Date(value).toISOString();
  return <time dateTime={iso} title={mounted ? Intl.DateTimeFormat().resolvedOptions().timeZone : 'UTC'}>
    {mounted ? formatDateTime(iso) : formatDateTime(iso, 'UTC')}
  </time>;
}
