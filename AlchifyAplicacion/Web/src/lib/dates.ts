type RestaurantDateTimeParts = {
  year: string;
  month: string;
  day: string;
  hour: string;
  minute: string;
};

function restaurantDateTimeParts(date = new Date(), timeZone?: string): RestaurantDateTimeParts {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone,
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

/** Calendar date in the supplied venue zone, or in the device zone by default. */
export function localIsoDate(date = new Date(), timeZone?: string) {
  const { year, month, day } = restaurantDateTimeParts(date, timeZone);
  return `${year}-${month}-${day}`;
}

/** Wall-clock HH:MM in an explicit venue zone, or the device zone by default. */
export function restaurantTime(date = new Date(), timeZone?: string) {
  const { hour, minute } = restaurantDateTimeParts(date, timeZone);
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

export function isToday(value: string, timeZone?: string) {
  return value === localIsoDate(new Date(), timeZone);
}

export function isTomorrow(value: string, timeZone?: string) {
  return value === addDays(localIsoDate(new Date(), timeZone), 1);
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

export function dateRelativeLabel(value: string, timeZone?: string) {
  if (isToday(value, timeZone)) return 'Hoy';
  if (isTomorrow(value, timeZone)) return 'Mañana';
  if (value === addDays(localIsoDate(new Date(), timeZone), -1)) return 'Ayer';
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
export function isPastDay(value: string, now = new Date(), timeZone?: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  return value < localIsoDate(now, timeZone);
}

/** Returns true when no new reservation can be created for the given date. */
export function isReservationBlockedDay(value: string, now = new Date(), timeZone?: string) {
  return isPastDay(value, now, timeZone) || isClosedDay(value);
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
export function getWeekDays(selectedDate: string, timeZone?: string): DayInfo[] {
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
      isToday: isToday(iso, timeZone),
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
 * Renders an absolute API timestamp in the device zone by default.
 * An explicit zone is only used for restaurant business rules.
 */
export function formatReservationTime(
  value?: string | null,
  timeZone?: string,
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
export function isReservationTimeInPast(fecha: string, hora: string, now = new Date(), timeZone?: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(hora)) {
    return false;
  }
  return `${fecha}T${hora}` <= `${localIsoDate(now, timeZone)}T${restaurantTime(now, timeZone)}`;
}

/**
 * Format start and end time from API response (e.g. 14:30 – 16:30)
 */
export function formatStartEnd(
  inicio?: string,
  fin?: string,
  fallbackHora?: string,
  timeZone?: string,
): string {
  const startTime = formatReservationTime(inicio, timeZone) || fallbackHora || '';
  const endTime = formatReservationTime(fin, timeZone);
  if (startTime && endTime) {
    return `${startTime} – ${endTime}`;
  }
  return startTime;
}

/** Device date for a UTC instant; YYYY-MM-DD inputs are calendar dates elsewhere. */
export function deviceDate(value: string) {
  const instant = new Date(value);
  return Number.isNaN(instant.getTime()) ? "" : localIsoDate(instant);
}

/** Include the device day when it differs from the selected restaurant day. */
export function deviceReservationTime(value: string, restaurantDay: string, fallback = "") {
  const time = formatReservationTime(value) || fallback;
  const day = deviceDate(value);
  return day && day !== restaurantDay ? `${time} · ${day.slice(8, 10)}/${day.slice(5, 7)}` : time;
}
