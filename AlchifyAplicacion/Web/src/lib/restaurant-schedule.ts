import type { RestaurantSchedule } from '../types/api';

function weekday(date: string) {
  const [year, month, day] = date.split('-').map(Number);
  return (new Date(year, month - 1, day).getDay() + 6) % 7;
}

function periodsForDate(schedule: RestaurantSchedule | null, date: string) {
  if (!schedule) return [];
  const exceptions = schedule.exceptions.filter((item) => item.service_date === date && item.period_type === 'kitchen');
  if (exceptions.length) {
    if (exceptions.some((item) => item.closed)) return [];
    return exceptions.flatMap((item) => item.start_time && item.end_time ? [[item.start_time, item.end_time] as const] : []);
  }
  return schedule.periods
    .filter((item) => item.period_type === 'kitchen' && item.weekday === weekday(date))
    .map((item) => [item.start_time.slice(0, 5), item.end_time.slice(0, 5)] as const);
}

export function isScheduleClosedDay(schedule: RestaurantSchedule | null, date: string) {
  return Boolean(schedule) && periodsForDate(schedule, date).length === 0;
}

export function isScheduleServiceTime(schedule: RestaurantSchedule | null, date: string, time: string) {
  if (!schedule) return true;
  return periodsForDate(schedule, date).some(([start, end]) => end <= start ? time >= start || time <= end : time >= start && time <= end);
}

export function scheduleSlots(schedule: RestaurantSchedule | null, date: string) {
  const slots = new Set<string>();
  for (const [start, end] of periodsForDate(schedule, date)) {
    let value = start;
    for (let count = 0; count < 48; count += 1) {
      slots.add(value);
      if (value === end) break;
      const [hour, minute] = value.split(':').map(Number);
      value = `${String((hour + (minute + 30 >= 60 ? 1 : 0)) % 24).padStart(2, '0')}:${String((minute + 30) % 60).padStart(2, '0')}`;
    }
  }
  return [...slots].sort();
}
