import { afterEach, expect, it, vi } from 'vitest';
import { calendarDate, currentCycle } from './billing';

afterEach(() => { vi.unstubAllEnvs(); });

it('changes the restaurant cycle at local midnight even with a UTC server', () => {
  vi.stubEnv('TZ', 'UTC');
  const now = new Date('2026-09-30T22:30:00Z');
  expect(currentCycle('2026-09-01', 1, calendarDate(now, 'Europe/Madrid'))).toEqual({ start: '2026-10-01', end: '2026-11-01' });
  expect(currentCycle('2026-09-01', 1, calendarDate(now, 'America/New_York'))).toEqual({ start: '2026-09-01', end: '2026-10-01' });
});
