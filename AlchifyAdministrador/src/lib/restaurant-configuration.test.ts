import { describe, expect, it } from 'vitest';
import { configurationSchema, environmentLink, greetingVariantPath, renderTemplate, TEMPLATE_EXAMPLE, validObjectPath, type RestaurantConfiguration } from './restaurant-configuration';

export function fixture(): RestaurantConfiguration {
  return {
    information: { name: 'Restaurante de pruebas', assistant_name: 'Ana', timezone: 'Europe/Madrid', language: 'es-ES', contact_email: 'admin@example.com', reservation_duration_minutes: 60, max_party_size: 40, numeracion_por_zona: false, active: true,
      initial_greeting: 'Hola', reservation_farewell: 'Hasta pronto', phone_reservation_farewell: 'Reserva confirmada', sms_reservation_template: 'Hola {nombre}, código {codigo}', sms_cancellation_message: 'Cancelada {nombre}', whatsapp_reservation_template: '{nombre}: {fecha} {hora}, {personas} en {ubicacion}. {codigo}' },
    schedule: [{ id: '1', weekday: 0, period_type: 'kitchen', start_time: '20:00', end_time: '02:00' }], exceptions: [],
    locations: [{ id: 'interior', nombre: 'Interior', mesas: [{ pk: '1', id: '1', capacidad: 4, activa: true }] }],
    resources: [{ id: '1', resource_type: 'system_prompt', object_path: 'prompts/system.md', content_type: 'text/markdown', enabled: true, required: true, sort_order: 0, sha256: null }],
  };
}

describe('restaurant configuration contracts', () => {
  it('accepts an overnight period and the documented template fields', () => expect(configurationSchema.safeParse(fixture()).success).toBe(true));
  it('rejects an overlapping period on the following weekday', () => {
    const value = fixture(); value.schedule.push({ id: null, weekday: 1, period_type: 'kitchen', start_time: '01:00', end_time: '03:00' });
    expect(configurationSchema.safeParse(value).success).toBe(false);
  });
  it('allows adjacent periods and handles the Sunday/Monday boundary', () => {
    const value = fixture(); value.schedule[0].weekday = 6;
    value.schedule.push({ id: null, weekday: 0, period_type: 'kitchen', start_time: '02:00', end_time: '04:00' });
    expect(configurationSchema.safeParse(value).success).toBe(true);
    value.schedule[1].start_time = '01:59'; expect(configurationSchema.safeParse(value).success).toBe(false);
  });
  it('rejects mixed closed/open exceptions and invalid calendar dates', () => {
    const value = fixture(); value.exceptions = [{ id: null, service_date: '2026-10-12', period_type: 'kitchen', closed: true, start_time: null, end_time: null }, { id: null, service_date: '2026-10-12', period_type: 'kitchen', closed: false, start_time: '13:00', end_time: '16:00' }];
    expect(configurationSchema.safeParse(value).success).toBe(false);
    value.exceptions = [{ ...value.exceptions[0], service_date: '2026-02-30' }]; expect(configurationSchema.safeParse(value).success).toBe(false);
  });
  it('rejects unknown template placeholders, field traversal and unmatched braces', () => {
    for (const template of ['{telefono}', '{nombre.__class__}', '{nombre', 'nombre}']) expect(() => renderTemplate(template, TEMPLATE_EXAMPLE)).toThrow();
    expect(renderTemplate('{{nombre}}: {nombre}', TEMPLATE_EXAMPLE)).toBe('{nombre}: Ana');
  });
  it('rejects duplicate tenant-local table IDs, resource paths and locations', () => {
    const value = fixture(); value.locations.push({ id: 'terraza', nombre: 'Terraza', mesas: [{ pk: '1', id: '1', capacidad: 2, activa: true }] });
    expect(configurationSchema.safeParse(value).success).toBe(false);
  });
  it('rejects invalid zones and unsafe object paths', () => {
    const value = fixture(); value.information.timezone = 'Not/AZone'; expect(configurationSchema.safeParse(value).success).toBe(false);
    for (const path of ['../secret.txt', 'https://example.com/a.txt', '/absolute.txt', 'context/../a.txt', 'context\\a.txt', 'context//a.txt']) expect(validObjectPath(path)).toBe(false);
    expect(validObjectPath('context/menu-del-dia.md')).toBe(true);
  });
  it('builds the backend voice variant paths and variable deep links', () => {
    expect(greetingVariantPath('audio/greeting.wav', 'Umbriel', 'buenos_dias')).toBe('audio/buenos_dias/greeting_umbriel.wav');
    expect(greetingVariantPath('audio/custom.wav', 'Umbriel', 'buenos_dias')).toBe(null);
    expect(environmentLink('restaurant', 'SALUDO_GRABACION')).toBe('/configuracion?restaurant=restaurant&variable=SALUDO_GRABACION');
  });
});
