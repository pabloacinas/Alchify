/** Time zone in which the restaurant operates and all reservations are scheduled. */
export const RESTAURANT_TIME_ZONE = 'Europe/Madrid';

type RestaurantDateTimeParts = {
  year: string;
  month: string;
  day: string;
  hour: string;
  minute: string;
};

function restaurantDateTimeParts(date = new Date()): RestaurantDateTimeParts {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: RESTAURANT_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(date);

  const value = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((part) => part.type === type)?.value || '';

  return {
    year: value('year'),
    month: value('month'),
    day: value('day'),
    hour: value('hour'),
    minute: value('minute'),
  };
}

/** Current calendar date at the restaurant, regardless of the device's zone. */
export function localIsoDate(date = new Date()) {
  const { year, month, day } = restaurantDateTimeParts(date);
  return `${year}-${month}-${day}`;
}

/** Current local time at the restaurant in HH:MM. */
export function restaurantTime(date = new Date()) {
  const { hour, minute } = restaurantDateTimeParts(date);
  return `${hour}:${minute}`;
}

function calendarIsoDate(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function addDays(value: string, amount: number) {
  const [year, month, day] = value.split('-').map(Number);
  // Midday UTC keeps this as calendar arithmetic, independent of the device zone.
  const next = new Date(Date.UTC(year, month - 1, day + amount, 12));
  return next.toISOString().slice(0, 10);
}

export function isToday(value: string) {
  return value === localIsoDate();
}

export function isTomorrow(value: string) {
  return value === addDays(localIsoDate(), 1);
}

export function friendlyDate(value: string) {
  const [year, month, day] = value.split('-').map(Number);
  const d = new Date(year, month - 1, day);
  const formatted = new Intl.DateTimeFormat('es-ES', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(d);

  // Capitalize first letter
  return formatted.charAt(0).toUpperCase() + formatted.slice(1);
}

export function dateRelativeLabel(value: string) {
  if (isToday(value)) return 'Hoy';
  if (isTomorrow(value)) return 'Mañana';
  if (value === addDays(localIsoDate(), -1)) return 'Ayer';
  return null;
}

export function getServiceShift(timeStr: string): 'comida' | 'cena' {
  const [hours] = timeStr.split(':').map(Number);
  return hours < 17 ? 'comida' : 'cena';
}

/** Reservation windows exposed by the restaurant's kitchen schedule. */
export const RESERVATION_SERVICE_WINDOWS = [
  ['13:00', '15:30'],
  ['20:30', '23:00'],
] as const;

/** Weekdays the restaurant is closed (0 = Monday … 6 = Sunday). */
export const CLOSED_WEEKDAYS = [0, 1] as const;

/** Returns true when the restaurant is closed on the given ISO date. */
export function isClosedDay(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split('-').map(Number);
  // getDay(): 0 = Sunday; normalized so 0 = Monday to match the backend schedule.
  const weekday = (new Date(year, month - 1, day).getDay() + 6) % 7;
  return CLOSED_WEEKDAYS.includes(weekday as (typeof CLOSED_WEEKDAYS)[number]);
}

/** Returns true when the ISO date is before today at the restaurant. */
export function isPastDay(value: string, now = new Date()) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  return value < localIsoDate(now);
}

/** Returns true when no new reservation can be created for the given date. */
export function isReservationBlockedDay(value: string, now = new Date()) {
  return isPastDay(value, now) || isClosedDay(value);
}

/** Returns true when a local HH:MM value can be used to create a reservation. */
export function isReservationServiceTime(timeStr: string) {
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(timeStr)) return false;
  return RESERVATION_SERVICE_WINDOWS.some(([start, end]) => timeStr >= start && timeStr <= end);
}

export type DayInfo = {
  date: string;
  dayShort: string;
  dayNumber: number;
  isToday: boolean;
};

/**
 * Returns a 7-day strip anchored around the selected date
 * (e.g. from Monday to Sunday of that week).
 */
export function getWeekDays(selectedDate: string): DayInfo[] {
  const [year, month, day] = selectedDate.split('-').map(Number);
  const current = new Date(year, month - 1, day);

  // Calculate Monday of the week (0 is Sunday, 1 is Monday in JS)
  const dayOfWeek = current.getDay();
  const diffToMonday = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
  const monday = new Date(year, month - 1, day + diffToMonday);

  const days: DayInfo[] = [];
  const shortNames = ['LUN', 'MAR', 'MIÉ', 'JUE', 'VIE', 'SÁB', 'DOM'];

  for (let i = 0; i < 7; i++) {
    const d = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i);
    const iso = calendarIsoDate(d);
    days.push({
      date: iso,
      dayShort: shortNames[i],
      dayNumber: d.getDate(),
      isToday: isToday(iso),
    });
  }

  return days;
}

export function timeAgo(value: string) {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(value).getTime()) / 60000));
  if (minutes < 1) return 'ahora';
  if (minutes < 60) return `hace ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `hace ${hours} h`;
  return new Intl.DateTimeFormat('es-ES', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}

export function formatPhone(phone: string): string {
  const cleaned = phone.replace(/\D/g, '');
  if (cleaned.length === 9) {
    return `${cleaned.slice(0, 3)} ${cleaned.slice(3, 6)} ${cleaned.slice(6, 9)}`;
  }
  return phone;
}

/**
 * Renders an API timestamp in the restaurant's timezone. API timestamps are
 * UTC instants, while `hora_local` is the reservation's local wall-clock time.
 */
export function formatReservationTime(
  value?: string | null,
  timeZone = RESTAURANT_TIME_ZONE,
): string {
  if (!value || !value.includes('T')) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat('en-GB', {
    timeZone,
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).format(date);
}

/** Returns true when the selected local restaurant slot has already started. */
export function isReservationTimeInPast(fecha: string, hora: string, now = new Date()) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(hora)) {
    return false;
  }
  return `${fecha}T${hora}` <= `${localIsoDate(now)}T${restaurantTime(now)}`;
}

/**
 * Format start and end time from API response (e.g. 14:30 – 16:30)
 */
export function formatStartEnd(
  inicio?: string,
  fin?: string,
  fallbackHora?: string,
  timeZone = RESTAURANT_TIME_ZONE,
): string {
  const startTime = formatReservationTime(inicio, timeZone) || fallbackHora || '';
  const endTime = formatReservationTime(fin, timeZone);
  if (startTime && endTime) {
    return `${startTime} – ${endTime}`;
  }
  return startTime;
}
