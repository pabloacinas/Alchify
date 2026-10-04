import { describe, expect, it } from 'vitest';

import { addDays, formatStartEnd, isReservationTimeInPast, localIsoDate } from '../src/lib/dates';

describe('dates', () => {
  it('crosses month boundaries without UTC drift', () => {
    expect(addDays('2026-08-31', 1)).toBe('2026-09-01');
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28');
  });

  it('formats calendar dates in the restaurant timezone', () => {
    expect(localIsoDate(new Date('2026-08-18T22:30:00Z'), 'Europe/Madrid')).toBe('2026-08-19');
  });

  it('formats UTC API timestamps in Madrid time', () => {
    expect(formatStartEnd('2026-08-19T20:00:00Z', '2026-08-19T21:00:00Z', '22:00', 'Europe/Madrid')).toBe(
      '22:00 – 23:00'
    );
  });

  it('uses the restaurant timezone supplied by the API', () => {
    expect(formatStartEnd('2026-08-19T20:00:00Z', '2026-08-19T23:00:00Z', undefined, 'UTC')).toBe(
      '20:00 – 23:00'
    );
  });

  it('detects past reservation slots using Madrid time rather than device time', () => {
    const now = new Date('2026-08-19T20:12:00Z');
    expect(isReservationTimeInPast('2026-08-19', '22:00', now, 'Europe/Madrid')).toBe(true);
    expect(isReservationTimeInPast('2026-08-19', '22:30', now, 'Europe/Madrid')).toBe(false);
  });
});
