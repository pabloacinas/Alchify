import { afterEach, expect, it, vi } from 'vitest';
import { deviceDate, deviceReservationTime, formatStartEnd, isReservationTimeInPast, localIsoDate } from '../src/lib/dates';

afterEach(() => { vi.unstubAllEnvs(); });

it('displays absolute instants in the device zone and identifies a different day', () => {
  vi.stubEnv('TZ', 'America/New_York');
  expect(formatStartEnd('2026-10-04T00:30:00Z', '2026-10-04T01:30:00Z')).toBe('20:30 – 21:30');
  expect(deviceDate('2026-10-04T00:30:00Z')).toBe('2026-10-03');
  expect(deviceReservationTime('2026-10-04T00:30:00Z', '2026-10-04')).toBe('20:30 · 03/10');
});

it('uses the selected venue for calendar rules independently of device zone', () => {
  vi.stubEnv('TZ', 'UTC');
  const now = new Date('2026-10-04T00:30:00Z');
  expect(localIsoDate(now, 'America/New_York')).toBe('2026-10-03');
  expect(isReservationTimeInPast('2026-10-03', '21:00', now, 'America/New_York')).toBe(false);
  expect(localIsoDate(now, 'Europe/Madrid')).toBe('2026-10-04');
});
