import { describe, expect, it } from 'vitest';

import { addDays, localIsoDate } from '../src/lib/dates';

describe('dates', () => {
  it('crosses month boundaries without UTC drift', () => {
    expect(addDays('2026-08-31', 1)).toBe('2026-09-01');
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28');
  });

  it('formats local calendar dates', () => {
    expect(localIsoDate(new Date(2026, 7, 18, 23, 30))).toBe('2026-08-18');
  });
});

