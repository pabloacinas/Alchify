import { describe, expect, it } from 'vitest';

import { scheduleSlots, scheduleSlotsForShift } from '../src/lib/restaurant-schedule';
import type { RestaurantSchedule } from '../src/types/api';

const date = '2026-10-05'; // lunes

function schedule(...periods: [string, string][]): RestaurantSchedule {
  return {
    timezone: 'Europe/Madrid',
    reservation_duration_minutes: 90,
    periods: periods.map(([start_time, end_time]) => ({
      weekday: 0, period_type: 'kitchen', start_time, end_time,
    })),
    exceptions: [],
  };
}

describe('restaurant schedule slots', () => {
  it.each([
    ['13:00', '14:00', ['13:00', '13:15', '13:30', '13:45', '14:00']],
    ['13:15', '14:00', ['13:15', '13:30', '13:45', '14:00']],
    ['13:30', '14:15', ['13:30', '13:45', '14:00', '14:15']],
    ['13:45', '14:30', ['13:45', '14:00', '14:15', '14:30']],
    ['13:00', '13:45', ['13:00', '13:15', '13:30', '13:45']],
    ['13:15', '13:30', ['13:15', '13:30']],
  ])('generates quarter-hour slots for %s–%s', (start, end, expected) => {
    expect(scheduleSlots(schedule([start as string, end as string]), date)).toEqual(expected);
  });

  it('stops at a :45 closing time without leaking into the rest of the day', () => {
    const slots = scheduleSlots(schedule(['13:00', '15:45']), date);
    expect(slots).toHaveLength(12);
    expect(slots[0]).toBe('13:00');
    expect(slots.at(-1)).toBe('15:45');
    expect(slots).not.toContain('16:00');
    expect(slots).not.toContain('00:00');
  });

  it('handles an overnight window and midnight closing', () => {
    expect(scheduleSlots(schedule(['23:30', '00:15']), date)).toEqual([
      '00:00', '00:15', '23:30', '23:45',
    ]);
    expect(scheduleSlots(schedule(['23:45', '00:00']), date)).toEqual(['00:00', '23:45']);
  });

  it('generates a full-day window without duplicate slots', () => {
    expect(scheduleSlots(schedule(['00:00', '00:00']), date)).toHaveLength(96);
  });

  it('combines multiple windows without duplicates or hours in the gap', () => {
    const value = schedule(['13:00', '13:30'], ['20:15', '20:45'], ['20:45', '21:00']);
    expect(scheduleSlots(value, date)).toEqual([
      '13:00', '13:15', '13:30', '20:15', '20:30', '20:45', '21:00',
    ]);
    expect(scheduleSlotsForShift(value, date, 'comida')).toEqual(['13:00', '13:15', '13:30']);
    expect(scheduleSlotsForShift(value, date, 'cena')).toEqual(['20:15', '20:30', '20:45', '21:00']);
  });

  it('uses kitchen exceptions instead of weekly periods and respects closed days', () => {
    const value = schedule(['13:00', '15:45']);
    value.periods.push({ weekday: 0, period_type: 'opening', start_time: '09:00', end_time: '23:00' });
    value.exceptions.push({
      service_date: date, period_type: 'kitchen', closed: false, start_time: '14:15', end_time: '14:45',
    });
    expect(scheduleSlots(value, date)).toEqual(['14:15', '14:30', '14:45']);
    value.exceptions[0].closed = true;
    expect(scheduleSlots(value, date)).toEqual([]);
    expect(scheduleSlots(schedule(['13:00', '15:45']), '2026-10-06')).toEqual([]);
    expect(scheduleSlots(null, date)).toEqual([]);
  });
});
