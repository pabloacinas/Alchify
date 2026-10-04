export function formatMoney(amount: number | null | undefined, currency = 'EUR'): string {
  if (amount == null) return '—';
  return new Intl.NumberFormat('es-ES', { style: 'currency', currency }).format(amount);
}

export function formatDateTime(iso: string | Date, timeZone?: string): string {
  return new Intl.DateTimeFormat('es-ES', { dateStyle: 'medium', timeStyle: 'short', timeZone }).format(new Date(iso));
}

export function formatDate(iso: string | Date): string {
  return new Intl.DateTimeFormat('es-ES', { dateStyle: 'medium' }).format(new Date(iso));
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—';
  if (seconds < 60) return `${Math.round(seconds)}s`;
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  return `${m}m ${s}s`;
}

export function formatNumber(value: number | null | undefined, decimals = 0): string {
  if (value == null) return '—';
  return value.toLocaleString('es-ES', { maximumFractionDigits: decimals });
}

export function formatPhone(value: string): string {
  return value.replace(/(\d{3})(\d{3})(\d{3})(\d{3})/, '$1 $2 $3 $4');
}

export function formatWeekday(day: number): string {
  return ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'][day] ?? String(day);
}

export function humanLabel(value: string, mapping: Record<string, string>): string {
  return mapping[value] ?? value;
}
