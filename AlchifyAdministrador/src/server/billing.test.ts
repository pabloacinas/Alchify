import { describe, expect, it } from 'vitest';
import { addMonths, calculateEstimate, currentCycle, dateOnly } from './billing';

describe('billing calculations', () => {
  it('normalizes PostgreSQL date values', () => {
    expect(dateOnly('2026-09-02')).toBe('2026-09-02');
    expect(dateOnly(new Date('2026-09-02T00:00:00Z'))).toBe('2026-09-02');
  });

  it('keeps month ends valid when adding months', () => {
    expect(addMonths('2026-01-31', 1)).toBe('2026-02-28');
    expect(addMonths('2026-07-17', 3)).toBe('2026-10-17');
  });

  it('finds the current cycle from the subscription start', () => {
    expect(currentCycle('2026-01-17', 3, '2026-09-02')).toEqual({ start: '2026-07-17', end: '2026-10-17' });
    expect(currentCycle('2026-01-31', 1, '2026-02-28')).toEqual({ start: '2026-02-28', end: '2026-03-31' });
  });

  it('charges fixed fee for the interval and only overage variable cost', () => {
    const result = calculateEstimate([
      { code: 'voice', name: 'Voz', description: '', fixed_fee: 10, meter_code: 'voice_minutes', included_units: 100, unit_label: 'min', overage_unit_price: 0.09, is_addon: false, enabled: true, sort_order: 1 },
      { code: 'disabled', name: 'No', description: '', fixed_fee: 100, meter_code: 'sms', included_units: 0, unit_label: 'sms', overage_unit_price: 1, is_addon: true, enabled: false, sort_order: 2 },
    ], [{ meter_code: 'voice_minutes', quantity: 350 }], 3);
    expect(result.fixedAmount).toBe(30);
    expect(result.variableAmount).toBeCloseTo(4.5);
    expect(result.currentTotal).toBeCloseTo(34.5);
  });
});
