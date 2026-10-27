import { z } from 'zod';

export const CONFIGURATION_BODY_LIMIT = 4 * 1024 * 1024;
export const requestTimeoutSchema = z.number().int('Indica segundos enteros.').min(1, 'El mínimo es 1 segundo.').max(3600, 'El máximo es 3600 segundos (60 minutos).');
export const RESOURCE_TYPES = ['system_prompt', 'restaurant_instructions', 'context_document', 'greeting_audio'] as const;
export const GREETING_PERIODS = ['buenos_dias', 'buenas_tardes', 'buenas_noches'] as const;
export const MESSAGE_FIELDS = ['initial_greeting', 'reservation_farewell', 'phone_reservation_farewell', 'sms_reservation_template', 'sms_cancellation_message', 'whatsapp_reservation_template'] as const;
export const INFORMATION_FIELDS = ['name', 'assistant_name', 'timezone', 'language', 'contact_email', 'reservation_duration_minutes', 'max_party_size', 'numeracion_por_zona', 'active', ...MESSAGE_FIELDS] as const;

const databaseId = z.string().regex(/^[1-9][0-9]*$/, 'Identificador no válido.').nullable();
const time = z.string().regex(/^([01][0-9]|2[0-3]):[0-5][0-9]$/, 'Indica una hora válida.');
const periodType = z.enum(['opening', 'kitchen']);
const path = z.string().min(1).max(500).refine(validObjectPath, 'Usa una ruta relativa sin carpetas .. ni caracteres especiales.');
const text = z.string().max(100_000, 'El texto supera 100.000 caracteres.');

export function validObjectPath(value: string) {
  return /^[A-Za-z0-9][A-Za-z0-9._/-]*$/.test(value) && !value.split('/').some((part) => !part || part === '.' || part === '..');
}

export const configurationSchema = z.object({
  information: z.object({
    name: z.string().trim().min(1).max(160), assistant_name: z.string().trim().min(1).max(80),
    timezone: z.string().trim().min(1).max(64).refine((value) => { try { new Intl.DateTimeFormat('es', { timeZone: value }); return true; } catch { return false; } }, 'Zona horaria IANA no válida.'),
    language: z.string().trim().min(2).max(16).refine((value) => { try { return Intl.getCanonicalLocales(value).length === 1; } catch { return false; } }, 'Código de idioma no válido.'),
    contact_email: z.email().max(255), reservation_duration_minutes: z.number().int().min(1).max(1440),
    max_party_size: z.number().int().min(1).max(1000), numeracion_por_zona: z.boolean(), active: z.boolean(),
    initial_greeting: text, reservation_farewell: text, phone_reservation_farewell: text,
    sms_reservation_template: text, sms_cancellation_message: text, whatsapp_reservation_template: text,
  }).strict(),
  schedule: z.array(z.object({ id: databaseId, weekday: z.number().int().min(0).max(6), period_type: periodType, start_time: time, end_time: time }).strict()).max(1000),
  exceptions: z.array(z.object({ id: databaseId, service_date: z.iso.date(), period_type: periodType, closed: z.boolean(), start_time: time.nullable(), end_time: time.nullable() }).strict()).max(5000),
  locations: z.array(z.object({
    id: z.string().trim().min(1).max(128), nombre: z.string().trim().min(1).max(160),
    mesas: z.array(z.object({ pk: databaseId, id: databaseId, capacidad: z.number().int().min(1).max(1000), activa: z.boolean() }).strict()).max(1000),
  }).strict()).max(500),
  resources: z.array(z.object({ id: databaseId, resource_type: z.enum(RESOURCE_TYPES), object_path: path,
    content_type: z.string().max(120).nullable(), required: z.boolean(), enabled: z.boolean(), sort_order: z.number().int().min(0).max(9999),
    sha256: z.string().regex(/^[a-f0-9]{64}$/i).nullable(),
  }).strict()).max(500),
}).strict().superRefine((value, ctx) => {
  const issue = (at: (string | number)[], message: string) => ctx.addIssue({ code: 'custom', path: at, message });
  const unique = (values: Array<string | null>, at: string, label: string) => {
    const present = values.filter((item) => item !== null);
    if (new Set(present).size !== present.length) issue([at], `${label} duplicados.`);
  };
  unique(value.locations.map((l) => l.id), 'locations', 'Identificadores de ubicación');
  unique(value.locations.map((l) => l.nombre), 'locations', 'Nombres de ubicación');
  unique(value.locations.flatMap((l) => l.mesas.map((m) => m.pk)), 'locations', 'Identificadores internos de mesa');
  const tableNumbers = new Set<string>();
  value.locations.forEach((location, locationIndex) => location.mesas.forEach((table, tableIndex) => {
    if (table.pk !== null && table.id === null) issue(['locations', locationIndex, 'mesas', tableIndex, 'id'], 'Una mesa existente necesita número.');
    if (table.id === null) return;
    const key = JSON.stringify([value.information.numeracion_por_zona ? location.id : '', BigInt(table.id).toString()]);
    if (tableNumbers.has(key)) issue(['locations', locationIndex, 'mesas', tableIndex, 'id'], 'Número de mesa duplicado en el ámbito de numeración seleccionado.');
    tableNumbers.add(key);
  }));
  unique(value.resources.map((r) => r.object_path), 'resources', 'Rutas de recurso');
  for (const section of ['schedule', 'exceptions', 'resources'] as const) unique(value[section].map((r) => r.id), section, 'Identificadores');
  for (const field of ['sms_reservation_template', 'sms_cancellation_message', 'whatsapp_reservation_template'] as const) {
    try { renderTemplate(value.information[field], field === 'sms_cancellation_message' ? { nombre: 'Ana' } : TEMPLATE_EXAMPLE); }
    catch (error) { issue(['information', field], (error as Error).message); }
  }
  value.exceptions.forEach((row, index) => {
    if (!row.closed && (!row.start_time || !row.end_time)) issue(['exceptions', index, 'start_time'], 'Un tramo abierto necesita inicio y fin.');
    const others = value.exceptions.filter((other, otherIndex) => otherIndex !== index && other.service_date === row.service_date && other.period_type === row.period_type);
    if (others.length && (row.closed || others.some((other) => other.closed))) issue(['exceptions', index, 'closed'], 'No combines cierre y tramos para la misma fecha y tipo.');
  });
  // Intervalos semiabiertos para permitir tramos consecutivos; fin <= inicio cruza medianoche.
  const minutes = (v: string) => Number(v.slice(0, 2)) * 60 + Number(v.slice(3));
  const span = (start: string, end: string, offset = 0) => [minutes(start) + offset, minutes(end) + offset + (end <= start ? 1440 : 0)];
  value.schedule.forEach((row, index) => {
    const [start, end] = span(row.start_time, row.end_time, row.weekday * 1440);
    const overlap = value.schedule.some((other, otherIndex) => otherIndex !== index && other.period_type === row.period_type && [-10080, 0, 10080].some((shift) => {
      const [a, b] = span(other.start_time, other.end_time, other.weekday * 1440 + shift);
      return start < b && a < end;
    }));
    if (overlap) issue(['schedule', index, 'start_time'], 'Este tramo se solapa con otro horario del mismo tipo.');
  });
  value.exceptions.forEach((row, index) => {
    if (row.closed || !row.start_time || !row.end_time) return;
    const [start, end] = span(row.start_time, row.end_time);
    if (value.exceptions.some((other, otherIndex) => otherIndex !== index && !other.closed && other.service_date === row.service_date && other.period_type === row.period_type && other.start_time && other.end_time && (() => {
      const [a, b] = span(other.start_time, other.end_time); return start < b && a < end;
    })())) issue(['exceptions', index, 'start_time'], 'Esta excepción se solapa con otro tramo.');
  });
});

export type RestaurantConfiguration = z.infer<typeof configurationSchema>;
export type RestaurantResource = RestaurantConfiguration['resources'][number];
export type RestaurantEnvironment = { serviceName: string; etag: string | null; mode: string; voice: string; dynamicGreeting: boolean; durationOverride: number | null; durationVariable?: string | null; transferEnabled: boolean; requestTimeoutSeconds: number };
export type ConfigurationEditorData = { configuration: RestaurantConfiguration; version: string; environment: RestaurantEnvironment | null; requestTimeoutSeconds?: number; cloudError?: string; pendingBatch?: string | null };
export const TEMPLATE_EXAMPLE: Record<string, string> = { nombre: 'Ana', fecha: '15/10/2026', hora: '21:00', personas: '4', codigo: 'ABC123', ubicacion: 'Terraza' };
export const PROMPT_FIELDS = ['restaurant_name', 'assistant_name', 'current_datetime', 'weekday', 'locations', 'schedule_context', 'documents_context', 'specific_instructions'];

// Subconjunto seguro del formato Python usado por el backend: campos simples y llaves escapadas.
export function renderTemplate(template: string, fields: Record<string, string>) {
  let result = '';
  for (let i = 0; i < template.length; i++) {
    if ((template[i] === '{' || template[i] === '}') && template[i + 1] === template[i]) { result += template[i++]; continue; }
    if (template[i] === '}') throw new Error('Hay una llave de cierre sin apertura.');
    if (template[i] !== '{') { result += template[i]; continue; }
    const end = template.indexOf('}', i + 1);
    if (end === -1) throw new Error('Hay una llave de apertura sin cierre.');
    const name = template.slice(i + 1, end);
    if (!Object.hasOwn(fields, name)) throw new Error(`Placeholder no admitido: {${name}}.`);
    result += fields[name]; i = end;
  }
  return result;
}

export function greetingVariantPath(path: string, voice: string, period: string) {
  if (!path.endsWith('/greeting.wav') || !/^[a-z0-9_-]+$/i.test(voice) || !GREETING_PERIODS.includes(period as typeof GREETING_PERIODS[number])) return null;
  return `${path.slice(0, -'greeting.wav'.length)}${period}/greeting_${voice.toLowerCase()}.wav`;
}

export function environmentLink(restaurantId: string, variable?: string) {
  const params = new URLSearchParams({ restaurant: restaurantId });
  if (variable) params.set('variable', variable);
  return `/configuracion?${params}`;
}
