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
    return exceptions.flatMap((item) => item.start_time && item.end_time ? [[item.start_time.slice(0, 5), item.end_time.slice(0, 5)] as const] : []);
  }
  return schedule.periods
    .filter((item) => item.period_type === 'kitchen' && item.weekday === weekday(date))
    .map((item) => [item.start_time.slice(0, 5), item.end_time.slice(0, 5)] as const);
}

function sortedPeriodsForDate(schedule: RestaurantSchedule | null, date: string) {
  return [...periodsForDate(schedule, date)].sort(([startA], [startB]) => startA.localeCompare(startB));
}

function slotsForPeriods(periods: readonly (readonly [string, string])[]) {
  const slots = new Set<string>();
  for (const [start, end] of periods) {
    const startMinutes = minutesFromMidnight(start);
    const endMinutes = minutesFromMidnight(end);
    // Un cierre anterior o igual al inicio representa un tramo nocturno.
    const duration = endMinutes - startMinutes + (endMinutes <= startMinutes ? 24 * 60 : 0);
    for (let offset = 0; offset <= duration && offset < 24 * 60; offset += 15) {
      slots.add(addMinutesToTime(start, offset));
    }
    // Conserva el cierre inclusivo, incluso si no coincide con el intervalo.
    slots.add(end);
  }
  return [...slots].sort();
}

function minutesFromMidnight(time: string) {
  const [hour, minute] = time.slice(0, 5).split(':').map(Number);
  return hour * 60 + minute;
}

function addMinutesToTime(time: string, minutes: number) {
  const total = (minutesFromMidnight(time) + minutes) % (24 * 60);
  const normalized = total < 0 ? total + 24 * 60 : total;
  return `${String(Math.floor(normalized / 60)).padStart(2, '0')}:${String(normalized % 60).padStart(2, '0')}`;
}

export type ScheduleShift = 'todos' | 'comida' | 'cena';

export function isScheduleClosedDay(schedule: RestaurantSchedule | null, date: string) {
  return Boolean(schedule) && periodsForDate(schedule, date).length === 0;
}

export function isScheduleServiceTime(schedule: RestaurantSchedule | null, date: string, time: string) {
  if (!schedule) return true;
  return periodsForDate(schedule, date).some(([start, end]) => end <= start ? time >= start || time <= end : time >= start && time <= end);
}

export function scheduleSlots(schedule: RestaurantSchedule | null, date: string) {
  return slotsForPeriods(periodsForDate(schedule, date));
}

export function scheduleSlotsForShift(
  schedule: RestaurantSchedule | null,
  date: string,
  shift: ScheduleShift,
) {
  const periods = sortedPeriodsForDate(schedule, date);
  if (shift === 'todos') return slotsForPeriods(periods);
  if (shift === 'comida') return slotsForPeriods(periods.slice(0, 1));
  return slotsForPeriods(periods.slice(1));
}

export function isScheduleShiftTime(
  schedule: RestaurantSchedule | null,
  date: string,
  time: string,
  shift: ScheduleShift,
) {
  if (!schedule || shift === 'todos') return true;
  const normalizedTime = time.slice(0, 5);
  return scheduleSlotsForShift(schedule, date, shift).includes(normalizedTime);
}

export function scheduleTimeRangeLabel(schedule: RestaurantSchedule | null, startTime: string) {
  const duration = schedule?.reservation_duration_minutes;
  if (!duration || duration <= 0) return startTime;
  return `${startTime} - ${addMinutesToTime(startTime, duration)}`;
}

export function isScheduleTimeInRange(
  schedule: RestaurantSchedule | null,
  time: string,
  rangeStart: string,
) {
  const duration = schedule?.reservation_duration_minutes;
  if (!duration || duration <= 0) return time.slice(0, 5) === rangeStart;

  const start = minutesFromMidnight(rangeStart);
  const candidate = minutesFromMidnight(time);
  const end = start + duration;
  const adjustedCandidate = candidate < start && end >= 24 * 60 ? candidate + 24 * 60 : candidate;
  return adjustedCandidate >= start && adjustedCandidate < end;
}
